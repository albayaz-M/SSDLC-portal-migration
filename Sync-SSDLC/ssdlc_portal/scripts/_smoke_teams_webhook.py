"""
Smoke test for the Microsoft Teams Adaptive Card notifier.

Run with:
    Get-Content scripts\\_smoke_teams_webhook.py | .\\venv\\Scripts\\python.exe manage.py shell

What it does
------------
1. Builds the three card payloads (release_created, feature_created,
   feature_closed) against fake-but-realistic in-memory objects and
   pretty-prints them so you can eyeball the JSON shape.
2. Calls ``TeamsNotifier.send_event`` with a deliberately invalid
   webhook URL and asserts the dispatcher reports failure gracefully
   (no exception bubbles out).
3. (Optional) Posts one card to a real webhook URL when the env var
   ``SMOKE_TEAMS_HIT_LIVE_URL`` is set. By default the live network
   call is skipped so the smoke test is safe to run anywhere.

It does NOT create any database rows, so it is safe to run on a
production-shaped environment without polluting the data.
"""

import json
import os
import sys
from types import SimpleNamespace
from uuid import uuid4

# Django is already set up by the ``manage.py shell`` runner when this
# file is piped in. Import the notifier directly.
from core.services.teams_webhook import (
    TeamsNotifier,
    _format_date,
    build_feature_closed_card,
    build_feature_created_card,
    build_release_created_card,
    feature_closed_context,
    feature_created_context,
    release_created_context,
)


def _hr(label: str) -> None:
    print('\n' + '=' * 70)
    print(label)
    print('=' * 70)


def _make_fake_release(
    feature_count: int = 7,
    completed_count: int = 2,
    status_distribution: dict | None = None,
):
    project = SimpleNamespace(name='BoldSign', id=uuid4())
    # Default breakdown: 7 features spread across 4 statuses so the
    # grid preview shows a realistic layout. Override via
    # ``status_distribution`` when needed.
    if status_distribution is None:
        status_distribution = {
            'draft': 2,
            'in_progress': 2,
            'in_review': 1,
            'approved': completed_count,
        }
    # QuerySet-shaped stub: ``.count()``, ``.filter(...).count()``,
    # ``.exclude(...).count()`` and the
    # ``.values_list('status').annotate(n=Count('id'))`` chain used
    # by ``feature_status_breakdown``. The latter needs to return an
    # iterable of (status_value, n) tuples in real Django, so the
    # fake returns a list of (key, n) pairs from the distribution.
    raw_pairs = list(status_distribution.items())

    def _filter_counts(*args, **kwargs):
        # Accept the call patterns used by ``feature_closed_context``
        # (``filter(status__in=...)``) and return the appropriate
        # count from the distribution. Only the
        # ``status__in=FEATURE_CLOSED_STATUSES`` shape is meaningful
        # for the closed-context total; anything else is treated as
        # the full count.
        if 'status__in' in kwargs:
            codes = set(kwargs['status__in'])
            return sum(n for code, n in raw_pairs if code in codes)
        return sum(n for _, n in raw_pairs)

    def _exclude_counts(*args, **kwargs):
        if 'status__in' in kwargs:
            codes = set(kwargs['status__in'])
            return sum(n for code, n in raw_pairs if code not in codes)
        return 0

    features_stub = SimpleNamespace(
        count=lambda *a, **kw: sum(n for _, n in raw_pairs),
        filter=lambda *a, **kw: SimpleNamespace(count=_filter_counts),
        exclude=lambda *a, **kw: SimpleNamespace(count=_exclude_counts),
        # Mimic ``Release.features.values_list('status').annotate(n=Count('id'))``
        # by returning a list of (status, n) tuples in the same shape
        # the real QuerySet would yield.
        values_list=lambda *a, **kw: SimpleNamespace(
            annotate=lambda *a2, **kw2: raw_pairs,
        ),
    )
    return SimpleNamespace(
        id=uuid4(),
        project=project,
        project_id=project.id,
        version='V16.1',
        category='major',
        planned_release_date=None,
        features=features_stub,
    )


def _make_fake_feature(release=None, status='draft'):
    project = SimpleNamespace(name='BoldSign', id=uuid4())
    return SimpleNamespace(
        id=uuid4(),
        project=project,
        project_id=project.id,
        release=release,
        release_id=release.id if release is not None else None,
        name='2FA Enforcement for SSO users',
        status=status,
        planned_release_date=None,
    )


def main() -> int:
    """Run the smoke checks. Returns a Unix exit code (0 = pass)."""
    _hr('1. Build all three Adaptive Card payloads (no HTTP calls)')

    fake_release = _make_fake_release()
    fake_feature = _make_fake_feature(release=fake_release, status='in_progress')
    fake_feature_closed = _make_fake_feature(release=fake_release, status='approved')

    release_ctx = release_created_context(fake_release)
    feature_ctx = feature_created_context(fake_feature)
    closed_ctx = feature_closed_context(fake_feature_closed)

    # The context helpers above intentionally leave ``*_display`` empty
    # so callers can compute it themselves. For the smoke test we want
    # the JSON to be readable, so fill in the formatted date now.
    release_ctx['planned_release_date_display'] = _format_date(
        release_ctx.get('planned_release_date')
    )
    feature_ctx['planned_release_date_display'] = _format_date(
        feature_ctx.get('planned_release_date')
    )
    closed_ctx['planned_release_date_display'] = _format_date(
        closed_ctx.get('planned_release_date')
    )

    cards = {
        'release_created': build_release_created_card(release_ctx),
        'feature_created': build_feature_created_card(feature_ctx),
        'feature_closed':  build_feature_closed_card(closed_ctx),
    }

    for name, card in cards.items():
        print(f'\n--- {name} ---')
        print(json.dumps(card, indent=2, default=str))

    _hr('2. Dispatcher fails gracefully with invalid webhook URL')

    # Force a malformed webhook URL on the dispatcher so the call
    # below exercises the network-error / non-2xx paths even when
    # the project's TEAMS_WEBHOOK_URL is configured (which is the
    # common case now). The assertion is no longer "no URL
    # configured" because that depends on the local .env.
    from core.services import teams_webhook as _tw
    original_default = _tw._teams_default_webhook
    original_event_lookup = _tw._webhook_for_event
    _tw._teams_default_webhook = lambda: 'http://127.0.0.1:1/this-port-is-closed/'
    _tw._webhook_for_event = lambda event_type: 'http://127.0.0.1:1/this-port-is-closed/'
    try:
        notifier = TeamsNotifier(timeout=2)
        ok = notifier.send_event('release_created', release_ctx)
        assert ok is False, 'expected failure against a closed port'
        print('OK - send_event returned False (network error swallowed)')
    finally:
        _tw._teams_default_webhook = original_default
        _tw._webhook_for_event = original_event_lookup

    # Force a real network call against an obviously invalid URL.
    notifier2 = TeamsNotifier(timeout=2)
    try:
        ok2 = notifier2.send_raw(
            webhook_url='http://127.0.0.1:1/this-port-is-closed/',
            payload={
                'type': 'message',
                'attachments': [{
                    'contentType': 'application/vnd.microsoft.card.adaptive',
                    'content': cards['release_created'],
                }],
            },
            event_type='smoke-test',
        )
    except Exception as exc:
        print(f'FAIL - send_raw raised an exception: {exc}')
        return 1
    assert ok2 is False, 'expected failure for a closed port'
    print('OK - send_raw returned False (network error swallowed)')

    # Unknown event type must also fail gracefully.
    ok3 = notifier.send_event('definitely_not_a_real_event', {'whatever': 1})
    assert ok3 is False, 'unknown event should not succeed'
    print('OK - unknown event type returned False (no builder registered)')

    if os.environ.get('SMOKE_TEAMS_HIT_LIVE_URL'):
        _hr('3. Optional live POST (SMOKE_TEAMS_HIT_LIVE_URL set)')
        live_url = os.environ.get('SMOKE_TEAMS_HIT_LIVE_URL')
        print(f'POSTing feature_created card to: {live_url[:60]}...')
        ok4 = notifier.send_raw(
            webhook_url=live_url,
            payload={
                'type': 'message',
                'attachments': [{
                    'contentType': 'application/vnd.microsoft.card.adaptive',
                    'content': cards['feature_created'],
                }],
            },
            event_type='smoke-live',
        )
        print('Live POST result:', ok4)
    else:
        _hr('3. Skipping live POST (set SMOKE_TEAMS_HIT_LIVE_URL to enable)')

    _hr('SMOKE TEST PASSED')
    return 0


# ----------------------------------------------------------------------
# Invocation shim
# ----------------------------------------------------------------------
# Run the smoke test as soon as the file is imported. We avoid
# ``sys.exit`` so the script can be exec'd via
# ``manage.py shell -c "exec(open(...).read())"`` without taking
# the shell down with it. ``main()`` is idempotent and safe to call
# once per process.
# ----------------------------------------------------------------------
try:
    _smoke_rc = main()
except SystemExit as _se:  # pragma: no cover - defensive
    _smoke_rc = getattr(_se, 'code', 1)
print(f'\n[smoke] exit code: {_smoke_rc}')
