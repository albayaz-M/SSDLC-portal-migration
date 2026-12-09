"""
Microsoft Teams Webhook Notifier
================================

Sends Adaptive Card messages to Microsoft Teams Workflow / Power
Automate incoming-webhook URLs whenever a notable business event
happens inside the SSDLC Portal.

The module is intentionally **expandable**: new event types can be
added without touching the dispatcher. Each event type has a
configurable webhook URL (with a single global default) and a
builder function that produces the Adaptive Card payload.

Environment variables
---------------------
``TEAMS_ENABLED``  (bool, default ``True``) – master switch.

``TEAMS_WEBHOOK_URL``  (str, default ``''``) – the *default* Workflow
incoming-webhook URL. When this is empty the service is a no-op
(this is how the dev environment is supposed to work).

``TEAMS_WEBHOOK_URL_<EVENT_KEY>``  (str, optional) – per-event
overrides. ``<EVENT_KEY>`` is the upper-snake-case form of the event
type key, e.g. ``TEAMS_WEBHOOK_URL_RELEASE_CREATED``. When set, this
URL is used for the matching event instead of the default.

``TEAMS_TIMEOUT_SECONDS``  (int, default 10) – HTTP timeout for the
outgoing POST.

``TEAMS_BASE_URL``  (str, optional) – overrides the host used when
building absolute URLs into the adaptive card "Open" action. When
empty the service falls back to ``settings.ALLOWED_HOSTS[0]`` (same
fallback the BoldDesk integration uses).

Event types (the current three)
-------------------------------
* ``release_created``  – fired when a ``Release`` row is created
  (either from the web UI or from the BoldDesk sync).
* ``feature_created``  – fired when a ``Feature`` row is created
  (either from the web UI or from the BoldDesk sync).
* ``feature_closed``   – fired when a ``Feature``'s status moves to
  ``approved`` or ``released`` (the two "done" status codes in
  ``FEATURE_STATUS_CHOICES``).

Adding a new event
------------------
1. Add a constant to ``TEAMS_EVENTS`` mapping the event key → the
   ``settings`` attribute to read for its webhook URL.
2. Add a ``build_<key>_card`` function that returns the Adaptive
   Card JSON body.
3. Register the card in ``_CARD_BUILDERS`` below.

That's it – ``TeamsNotifier.send_event('your_event', context)`` will
route the message to the right URL and call your builder.
"""

from __future__ import annotations

import json
import logging
from typing import Any, Dict, Iterable, Optional

import requests
from django.conf import settings
from django.db.models import Count
from django.utils import timezone

logger = logging.getLogger(__name__)


# ============================================================================
# Event registry
# ============================================================================
# The keys on the left are the public event identifiers used by callers
# (``TeamsNotifier.send_event("release_created", context)``). The values
# are the *setting attribute names* (without the ``TEAMS_WEBHOOK_URL_``
# prefix) that the dispatcher reads from ``django.conf.settings``. This
# keeps the env-var → URL mapping in a single, discoverable place.
# ============================================================================
TEAMS_EVENTS: Dict[str, str] = {
    'release_created': 'TEAMS_WEBHOOK_URL_RELEASE_CREATED',
    'feature_created': 'TEAMS_WEBHOOK_URL_FEATURE_CREATED',
    'feature_closed':  'TEAMS_WEBHOOK_URL_FEATURE_CLOSED',
}

# Statuses that are considered "feature closed" by the product. The
# Adaptive Card trigger fires whenever a Feature transitions INTO one
# of these (see ``_feature_status_to_closed`` in signals_teams.py).
FEATURE_CLOSED_STATUSES = {'approved', 'released'}


# Canonical order for the per-status breakdown shown in the
# ``feature_created`` / ``feature_closed`` cards. The codes are the
# exact values from ``FEATURE_STATUS_CHOICES`` (see core/models.py);
# any code that is missing on the release will simply be omitted from
# the rendered grid, but the order is always preserved.
FEATURE_BREAKDOWN_STATUS_ORDER = (
    'draft',
    'backlog',
    'on hold',
    'in_progress',
    'in_review',
    'appsec_pending',
    'vapt_pending',
    'approved',
    'released',
)


# ============================================================================
# Card builders
# ============================================================================
# Each builder returns the inner ``content`` object for an Adaptive Card,
# i.e. the dict that lives under
# ``attachments[0].content`` (the wrapping ``type``/``attachments`` is
# added by ``TeamsNotifier.send_event``).
# ============================================================================

def _format_date(value) -> str:
    """Format a date/datetime for the Adaptive Card, or ``'—'`` if empty."""
    if not value:
        return '—'
    try:
        # ``timezone.localtime`` keeps the project's configured TZ (IST).
        return timezone.localtime(value).strftime('%d %b %Y')
    except Exception:
        return str(value)


def _build_status_breakdown_block(breakdown):
    """
    Convert a breakdown dict (as produced by
    ``feature_status_breakdown``) into a renderable Adaptive Card
    block, or return ``None`` if there is nothing to show.

    The block is a ``Container`` containing:

      * a small caption ("Feature status in this release")
      * a 2-column ``ColumnSet`` — each column is a ``FactSet`` of
        ``{label: count}`` rows, split half/half. Splitting into two
        columns keeps the card visually compact even when the
        release has 5+ active statuses.

    Adaptive Cards v1.4 renders the resulting block in Teams
    Workflows without any extra host config. No images / icons are
    used so the card stays accessible on plain text clients too.
    """
    if not breakdown or not breakdown.get('has_release'):
        return None
    labels = breakdown.get('labels') or []
    if not labels:
        return None

    # Split the rows into two halves so the grid stays short.
    half = (len(labels) + 1) // 2
    left_rows = labels[:half]
    right_rows = labels[half:]

    def _factset(rows):
        return {
            'type': 'FactSet',
            'facts': [
                {'title': row['label'], 'value': str(row['count'])}
                for row in rows
            ],
        }

    columns = [{'type': 'Column', 'width': 'stretch', 'items': [_factset(left_rows)]}]
    if right_rows:
        columns.append({
            'type': 'Column',
            'width': 'stretch',
            'items': [_factset(right_rows)],
        })

    return {
        'type': 'Container',
        'spacing': 'Medium',
        'items': [
            {
                'type': 'TextBlock',
                'text': f"Feature status in this release (total {breakdown['total']})",
                'weight': 'Bolder',
                'isSubtle': True,
                'wrap': True,
            },
            {
                'type': 'ColumnSet',
                'columns': columns,
            },
        ],
    }


def _build_release_card_content(
    *,
    title: str,
    color: str,
    product: str,
    release_version: str,
    release_type: str,
    planned_release_date: str,
    release_url: str,
    extra_facts: Optional[Iterable[Dict[str, str]]] = None,
) -> Dict[str, Any]:
    """
    Internal helper that returns the ``content`` body of the Adaptive
    Card used for the *release created* notification.

    The shape is kept very small on purpose: a ``TextBlock`` title and
    a ``FactSet`` of key/value pairs. The ``OpenUrl`` action always
    points at the release detail page.
    """
    facts: list = [
        {'title': 'Product', 'value': product or '—'},
        {'title': 'Release Version', 'value': release_version or '—'},
        {'title': 'Release Type', 'value': release_type or '—'},
        {'title': 'Planned Release Date', 'value': planned_release_date or '—'},
    ]
    if extra_facts:
        facts.extend(list(extra_facts))

    body: list = [
        {
            'type': 'TextBlock',
            'text': title,
            'weight': 'Bolder',
            'size': 'Large',
            'color': color,
        },
        {
            'type': 'FactSet',
            'facts': facts,
        },
    ]
    actions: list = []
    if release_url:
        actions.append({
            'type': 'Action.OpenUrl',
            'title': 'Open Release',
            'url': release_url,
        })

    return {
        '$schema': 'http://adaptivecards.io/schemas/adaptive-card.json',
        'type': 'AdaptiveCard',
        'version': '1.4',
        'body': body,
        'actions': actions,
    }


def build_release_created_card(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Build the Adaptive Card payload for a *new release created* event.

    Expected keys in ``context``:
        * ``product`` (str) – Project name.
        * ``version`` (str) – Release version (e.g. ``V16.1``).
        * ``category_display`` (str) – Human-readable release type
          (e.g. ``Major Release``). Falls back to the raw ``category``
          value when the display is not provided.
        * ``planned_release_date`` (datetime/str/None) – Planned date.
        * ``release_url`` (str) – Absolute URL to the release detail.
    """
    return _build_release_card_content(
        title='🚀 New Release Created',
        color='Good',
        product=context.get('product', ''),
        release_version=context.get('version', ''),
        release_type=context.get('category_display') or context.get('category', ''),
        planned_release_date=context.get('planned_release_date_display', ''),
        release_url=context.get('release_url', ''),
    )


def build_feature_created_card(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Build the Adaptive Card payload for a *new feature created* event.

    Expected keys in ``context``:
        * ``feature_name`` (str)
        * ``product`` (str)
        * ``release_version`` (str) – ``'(no release)'`` when feature
          is not linked to a release.
        * ``feature_count_in_release`` (int/str) – total number of
          features in the same release.
        * ``planned_release_date`` (datetime/str/None)
        * ``feature_url`` (str)
        * ``status_breakdown`` (dict) – per-status breakdown of
          features in the same release (see
          ``feature_status_breakdown``). When the feature is not
          linked to a release the grid is omitted.
    """
    facts = [
        {'title': 'Feature', 'value': context.get('feature_name', '—')},
        {'title': 'Product', 'value': context.get('product', '—')},
        {
            'title': 'Release',
            'value': context.get('release_version') or '(no release)',
        },
        {
            'title': 'Features in this Release',
            'value': str(context.get('feature_count_in_release', '—')),
        },
        {
            'title': 'Planned Release Date',
            'value': context.get('planned_release_date_display', '—'),
        },
    ]

    body: list = [
        {
            'type': 'TextBlock',
            'text': '✨ New Feature Created',
            'weight': 'Bolder',
            'size': 'Large',
            'color': 'Accent',
        },
        {
            'type': 'FactSet',
            'facts': facts,
        },
    ]
    breakdown_block = _build_status_breakdown_block(
        context.get('status_breakdown'),
    )
    if breakdown_block is not None:
        body.append(breakdown_block)
    actions = []
    feature_url = context.get('feature_url', '')
    if feature_url:
        actions.append({
            'type': 'Action.OpenUrl',
            'title': 'Open Feature',
            'url': feature_url,
        })

    return {
        '$schema': 'http://adaptivecards.io/schemas/adaptive-card.json',
        'type': 'AdaptiveCard',
        'version': '1.4',
        'body': body,
        'actions': actions,
    }


def build_feature_closed_card(context: Dict[str, Any]) -> Dict[str, Any]:
    """
    Build the Adaptive Card payload for a *feature closed* event.

    Expected keys in ``context``:
        * ``feature_name`` (str)
        * ``release_version`` (str) – ``'(no release)'`` if not linked.
        * ``completed`` (int/str) – number of features completed in
          the same release.
        * ``remaining`` (int/str) – number of features still open
          in the same release.
        * ``planned_release_date`` (datetime/str/None)
        * ``feature_url`` (str)
        * ``release_url`` (str)
        * ``status_breakdown`` (dict) – per-status breakdown of
          features in the same release (see
          ``feature_status_breakdown``). When the feature is not
          linked to a release the grid is omitted.
    """
    facts = [
        {'title': 'Feature', 'value': context.get('feature_name', '—')},
        {
            'title': 'Release',
            'value': context.get('release_version') or '(no release)',
        },
        {
            'title': 'Completed in Release',
            'value': str(context.get('completed', '—')),
        },
        {
            'title': 'Remaining in Release',
            'value': str(context.get('remaining', '—')),
        },
        {
            'title': 'Planned Release Date',
            'value': context.get('planned_release_date_display', '—'),
        },
    ]

    body: list = [
        {
            'type': 'TextBlock',
            'text': '✅ Feature Closed',
            'weight': 'Bolder',
            'size': 'Large',
            'color': 'Good',
        },
        {
            'type': 'FactSet',
            'facts': facts,
        },
    ]
    breakdown_block = _build_status_breakdown_block(
        context.get('status_breakdown'),
    )
    if breakdown_block is not None:
        body.append(breakdown_block)
    actions: list = []
    release_url = context.get('release_url', '')
    feature_url = context.get('feature_url', '')
    if release_url:
        actions.append({
            'type': 'Action.OpenUrl',
            'title': 'Open Release',
            'url': release_url,
        })
    if feature_url:
        actions.append({
            'type': 'Action.OpenUrl',
            'title': 'Open Feature',
            'url': feature_url,
        })

    return {
        '$schema': 'http://adaptivecards.io/schemas/adaptive-card.json',
        'type': 'AdaptiveCard',
        'version': '1.4',
        'body': body,
        'actions': actions,
    }


# Map event key → card builder. Add new entries here when introducing
# additional event types.
_CARD_BUILDERS: Dict[str, Any] = {
    'release_created': build_release_created_card,
    'feature_created': build_feature_created_card,
    'feature_closed':  build_feature_closed_card,
}


# ============================================================================
# URL / settings helpers
# ============================================================================

def _setting(key: str, default: Any = None) -> Any:
    """Read a setting with a graceful fallback when not configured."""
    return getattr(settings, key, default)


def _teams_enabled() -> bool:
    return bool(_setting('TEAMS_ENABLED', True))


def _teams_default_webhook() -> str:
    return (_setting('TEAMS_WEBHOOK_URL', '') or '').strip()


def _webhook_for_event(event_type: str) -> str:
    """
    Return the webhook URL for ``event_type``. The lookup order is:

        1. ``TEAMS_WEBHOOK_URL_<EVENT_KEY>``  (per-event override)
        2. ``TEAMS_WEBHOOK_URL``  (default)

    Returns an empty string when neither is configured (the dispatcher
    will then no-op and log a warning).
    """
    if event_type not in TEAMS_EVENTS:
        return ''
    override_key = TEAMS_EVENTS[event_type]
    override = (_setting(override_key, '') or '').strip()
    if override:
        return override
    return _teams_default_webhook()


def _teams_base_url() -> str:
    """
    Return the host used to build absolute URLs in the Adaptive Card
    "Open" actions.

    Resolution order:
        1. ``settings.TEAMS_BASE_URL`` if set
        2. ``settings.ALLOWED_HOSTS[0]`` (mirrors BoldDesk fallback)
        3. ``'localhost:8000'`` last-resort default

    Includes scheme (http:// or https://). Forwards the choice to
    ``_SECURE_PROXIES`` below so it can be overridden per deployment.
    """
    base = (_setting('TEAMS_BASE_URL', '') or '').strip()
    if base:
        return base.rstrip('/')

    host = ''
    allowed = _setting('ALLOWED_HOSTS', []) or []
    if allowed:
        host = allowed[0]

    if not host:
        host = 'localhost:8000'

    # Use https unless the host is explicitly localhost / 127.0.0.1
    scheme = 'http' if host.split(':')[0] in {'localhost', '127.0.0.1'} else 'https'
    return f'{scheme}://{host}'


def build_release_url(release) -> str:
    """Return the absolute URL to a Release detail page (for card actions)."""
    return f"{_teams_base_url()}/releases/{release.id}/"


def build_feature_url(feature) -> str:
    """Return the absolute URL to a Feature detail page (for card actions)."""
    return f"{_teams_base_url()}/features/{feature.id}/"


def release_category_display(release) -> str:
    """
    Return a human-readable label for ``release.category``. The model
    already exposes ``get_category_display`` but we wrap it so callers
    can pass a category *string* (e.g. when it came from a BoldDesk
    payload) instead of a model instance.
    """
    raw = getattr(release, 'category', '') or ''
    # The model field's display method knows the choice list.
    display_method = getattr(release, 'get_category_display', None)
    if callable(display_method):
        try:
            return display_method()
        except Exception:
            return raw
    return raw


# ============================================================================
# Dispatcher
# ============================================================================

class TeamsNotifier:
    """
    Single entry point for sending Adaptive Card messages to Microsoft
    Teams. Wraps the HTTP call in try/except so a Teams outage never
    bubbles back into the request lifecycle that triggered the
    notification.
    """

    def __init__(self, timeout: Optional[int] = None):
        self.timeout = timeout or int(_setting('TEAMS_TIMEOUT_SECONDS', 10))

    # -----------------------------------------------------------------
    # Public API
    # -----------------------------------------------------------------
    def send_event(self, event_type: str, context: Dict[str, Any]) -> bool:
        """
        Build the Adaptive Card for ``event_type`` and POST it to the
        configured webhook URL.

        Returns ``True`` when the HTTP call returns 2xx, ``False`` for
        any failure (including: master switch off, no webhook
        configured, unknown event type, network error, non-2xx
        response, payload validation error). All failures are logged
        at WARNING/ERROR level so the dev can find them in
        ``logs/debug.log``.
        """
        if not _teams_enabled():
            logger.debug('[Teams] Notifier disabled (TEAMS_ENABLED=False); skipping %s', event_type)
            return False

        if event_type not in _CARD_BUILDERS:
            logger.warning(
                '[Teams] No card builder registered for event %r. '
                'Add one to core.services.teams_webhook._CARD_BUILDERS.',
                event_type,
            )
            return False

        webhook = _webhook_for_event(event_type)
        if not webhook:
            logger.info(
                '[Teams] No webhook configured for event %r '
                '(set TEAMS_WEBHOOK_URL or TEAMS_WEBHOOK_URL_<EVENT>). '
                'Skipping send.',
                event_type,
            )
            return False

        try:
            card_content = _CARD_BUILDERS[event_type](context)
        except Exception as exc:
            logger.error(
                '[Teams] Card builder %s raised %s; context=%s',
                event_type, exc, context,
            )
            return False

        payload = {
            'type': 'message',
            'attachments': [
                {
                    'contentType': 'application/vnd.microsoft.card.adaptive',
                    'content': card_content,
                }
            ],
        }

        return self._post(webhook, payload, event_type=event_type)

    def send_raw(self, webhook_url: str, payload: Dict[str, Any], *, event_type: str = 'custom') -> bool:
        """
        Send a pre-built payload to a specific webhook URL. Useful for
        ad-hoc tests or for callers that want to bypass the registry.
        """
        return self._post(webhook_url, payload, event_type=event_type)

    # -----------------------------------------------------------------
    # Internals
    # -----------------------------------------------------------------
    def _post(self, webhook_url: str, payload: Dict[str, Any], *, event_type: str) -> bool:
        headers = {'Content-Type': 'application/json'}
        try:
            response = requests.post(
                webhook_url,
                headers=headers,
                data=json.dumps(payload),
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            logger.error(
                '[Teams] HTTP error sending %s to webhook: %s',
                event_type, exc,
            )
            return False

        if 200 <= response.status_code < 300:
            logger.info(
                '[Teams] Successfully posted %s (status=%s, webhook=%s...)',
                event_type, response.status_code, webhook_url[:40],
            )
            return True

        # Teams Workflow webhooks return "1" (text/plain) on success.
        # Some test webhooks return 202 with an empty body. Treat any
        # 2xx – including weird bodies – as success; everything else
        # is a failure.
        logger.warning(
            '[Teams] Non-2xx response for %s (status=%s, body=%s)',
            event_type, response.status_code, (response.text or '')[:200],
        )
        return False


# ============================================================================
# Context-builder helpers (used by the signal layer)
# ============================================================================
# These functions take Django model instances and produce the
# ``context`` dict consumed by the card builders. Keeping the logic
# here (instead of inlined in the signal) means a future API/UI
# trigger can reuse the exact same context shape.
# ============================================================================

def release_created_context(release) -> Dict[str, Any]:
    """Build the context dict for a freshly-created Release."""
    return {
        'product': release.project.name if release.project_id else '',
        'version': release.version,
        'category': release.category,
        'category_display': release_category_display(release),
        'planned_release_date': release.planned_release_date,
        'planned_release_date_display': _format_date(release.planned_release_date),
        'release_url': build_release_url(release),
    }


def feature_count_for_release(release) -> int:
    """Number of features linked to ``release`` (handles None safely)."""
    if release is None:
        return 0
    return release.features.count()


def feature_status_breakdown(release) -> Dict[str, Any]:
    """
    Compute a per-status breakdown of all features linked to
    ``release``. Returns a dict shaped like::

        {
            'total': 7,
            'counts': {'draft': 1, 'in_progress': 2, ...},         # raw codes
            'labels': [                                           # ordered, ready for display
                {'code': 'draft',       'label': 'Draft',        'count': 1},
                {'code': 'in_progress', 'label': 'In Progress',  'count': 2},
                ...
            ],
            'has_release': True,    # False when release is None
        }

    The order of ``labels`` follows ``FEATURE_BREAKDOWN_STATUS_ORDER``
    so the Adaptive Card renders the grid in a predictable layout
    (Draft → Backlog → On Hold → In Progress → In Review → Approved
    → Released). Statuses that don't appear on the release are
    omitted from ``labels`` so we never render a row of zeros.

    When ``release`` is None (a feature that is not linked to a
    release yet) the function still returns a well-formed dict with
    ``has_release=False`` and ``total=0``; the caller can then
    decide whether to render the breakdown at all.
    """
    if release is None:
        return {
            'total': 0,
            'counts': {},
            'labels': [],
            'has_release': False,
        }

    # Single GROUP BY query — one round trip, no per-status
    # follow-ups. ``status`` is already a CharField with a finite
    # choice set, so the result set is bounded by 7 rows.
    raw_counts = dict(
        release.features.values_list('status').annotate(n=Count('id'))
    )

    # Build the labels in the canonical display order. We look up
    # the human label via the model field's choice list so the grid
    # always shows exactly the text from FEATURE_STATUS_CHOICES
    # (Title Case with spaces) — no risk of drift between the card
    # and the rest of the UI.
    from ..models import FEATURE_STATUS_CHOICES  # local import: avoid Django app-loading order issues
    label_lookup = dict(FEATURE_STATUS_CHOICES)

    labels: list = []
    for code in FEATURE_BREAKDOWN_STATUS_ORDER:
        n = int(raw_counts.get(code, 0) or 0)
        if n <= 0:
            continue
        labels.append({
            'code': code,
            'label': label_lookup.get(code, code),
            'count': n,
        })

    return {
        'total': sum(item['count'] for item in labels),
        'counts': {k: int(v) for k, v in raw_counts.items()},
        'labels': labels,
        'has_release': True,
    }


def feature_created_context(feature) -> Dict[str, Any]:
    """Build the context dict for a freshly-created Feature."""
    release = feature.release if getattr(feature, 'release_id', None) else None
    planned = (
        feature.planned_release_date
        or (release.planned_release_date if release is not None else None)
    )
    breakdown = feature_status_breakdown(release)
    return {
        'feature_name': feature.name,
        'product': feature.project.name if feature.project_id else '',
        'release_version': release.version if release is not None else '',
        'feature_count_in_release': breakdown['total'] if breakdown['has_release'] else 0,
        'planned_release_date': planned,
        'planned_release_date_display': _format_date(planned),
        'feature_url': build_feature_url(feature),
        # Per-status breakdown of every feature in the same release
        # (including the one we just created). Empty list when the
        # feature is not linked to a release, so the card builder
        # can safely skip rendering the grid.
        'status_breakdown': breakdown,
    }


def feature_closed_context(feature) -> Dict[str, Any]:
    """Build the context dict for a Feature that has been closed."""
    release = feature.release if getattr(feature, 'release_id', None) else None

    completed = 0
    remaining = 0
    if release is not None:
        # "completed" mirrors the same definition Release.recompute_lifecycle
        # uses: status in {approved, released}.
        completed = release.features.filter(
            status__in=list(FEATURE_CLOSED_STATUSES),
        ).count()
        remaining = release.features.exclude(
            status__in=list(FEATURE_CLOSED_STATUSES),
        ).count()

    planned = (
        feature.planned_release_date
        or (release.planned_release_date if release is not None else None)
    )
    breakdown = feature_status_breakdown(release)

    return {
        'feature_name': feature.name,
        'release_version': release.version if release is not None else '',
        'completed': completed,
        'remaining': remaining,
        'planned_release_date': planned,
        'planned_release_date_display': _format_date(planned),
        'feature_url': build_feature_url(feature),
        'release_url': build_release_url(release) if release is not None else '',
        # Per-status breakdown of every feature in the same release
        # at the moment this feature transitioned to a closed state.
        'status_breakdown': breakdown,
    }
