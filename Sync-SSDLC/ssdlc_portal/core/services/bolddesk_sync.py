"""
BoldDesk Sync Service

Polls BoldDesk for "NOC" tickets with "Open" status and creates corresponding
SSDLC Features with full field mapping, alias resolution, and deduplication.

Supports both scheduled (automatic) and manual ("Run Now") execution.
Implements bi-directional sync: Feature status changes → BoldDesk ticket updates.

Per-user authentication
-----------------------
Engineers can register their own BoldDesk Personal Access Token (PAT) via the
Integrations page (``UserProfile.bolddesk_api_key``). When a phase is started
or completed by a specific engineer, the API client switches to that engineer's
token so the comment is attributed to them in BoldDesk instead of the shared
service account. The global ``BOLDDESK_API_KEY`` env var is still used as the
fallback for the initial ticket ingestion and for engineers who have not
configured a personal token.
"""

import logging
import os
import requests
from datetime import datetime
from typing import Optional, Dict, List
from urllib.parse import urljoin

from django.utils import timezone
from django.conf import settings

from core.models import Feature, Project, Release, Review, Team, SDLCPhase, UserProfile
from core.models import (
    APPSEC_TYPE_OF_CHANGE_IDS,
    VAPT_TYPE_OF_CHANGE_IDS,
    OSL_APPROVAL_TYPE_OF_CHANGE_IDS,
    normalize_release_version,
)
from core.models_bolddesk import BoldDeskSyncSchedule, BoldDeskSyncLog, BoldDeskFeatureMapping

logger = logging.getLogger(__name__)


# ----------------------------------------------------------------------------
# BoldDesk cf_release_type → Release.category mapping
# ----------------------------------------------------------------------------
# BoldDesk stores release type as a single numeric picklist id:
#   95 → Major Release
#   96 → Minor Release
#   97 → Hotfix Release
# SSDLC's ``Release.category`` uses string codes (major / minor / hotfix /
# internal). The map is centralised here so the mapping stays in one
# place and is easy to update if the BoldDesk ids ever change.
# 'internal' has no BoldDesk equivalent and must be set manually on the
# Release form. Unknown / missing ids return '' so the caller can
# decide whether to keep the existing value or fall back.
# ----------------------------------------------------------------------------
BOLD_DESK_RELEASE_TYPE_ID_TO_CATEGORY = {
    '95': 'major',
    '96': 'minor',
    '97': 'hotfix',
}


def bolddesk_release_type_id_to_category(bd_id) -> str:
    """
    Translate a BoldDesk ``cf_release_type`` picklist id to a
    ``Release.category`` code.

    Accepts both string and int input (BoldDesk sometimes sends ints
    for single-select values). Returns ``''`` for unknown / missing
    values so callers can choose to keep the existing category.
    """
    if bd_id in (None, ''):
        return ''
    key = str(bd_id).strip()
    return BOLD_DESK_RELEASE_TYPE_ID_TO_CATEGORY.get(key, '')


# ----------------------------------------------------------------------------
# BoldDesk default domain (also referenced by templates / views)
# ----------------------------------------------------------------------------
BOLDDESK_DOMAIN_DEFAULT = 'vapt.bolddesk.com'


# ----------------------------------------------------------------------------
# BoldDesk status identifiers
# ----------------------------------------------------------------------------
# The numbers below are the default BoldDesk status IDs used by the existing
# sync (in-queue=1002, in-progress=1001). They are surfaced as module-level
# constants so phase transitions can pick the right ID without hard-coding
# magic numbers in the call sites.
BOLDDESK_STATUS_OPEN = 1           # not currently used by sync but kept for completeness
BOLDDESK_STATUS_IN_PROGRESS = 1001  # ticket is being worked on
BOLDDESK_STATUS_IN_QUEUE = 1002     # ticket is acknowledged / queued

# Status transitions we want to comment on in the user's own voice.
# Values are Review.status codes that we recognise as "started" / "completed"
# milestones for a given (team, phase) review.
REVIEW_STATUS_STARTED = 'started'
REVIEW_STATUS_IN_PROGRESS = 'in_progress'
REVIEW_STATUS_APPROVED = 'approved'
REVIEW_STATUS_CLOSED = 'closed'

PHASE_START_STATUSES = {REVIEW_STATUS_STARTED, REVIEW_STATUS_IN_PROGRESS}
PHASE_COMPLETE_STATUSES = {REVIEW_STATUS_APPROVED, REVIEW_STATUS_CLOSED}


def _build_phase_message(team_name: str, phase_name: str, action: str) -> str:
    """
    Build a friendly HTML message that announces a phase change on the
    linked BoldDesk ticket. ``action`` must be either ``"started"`` or
    ``"completed"``.
    """
    if action == 'started':
        return (
            f"<p>Hello Team,</p>"
            f"<p>The <strong>{team_name}</strong> team has <strong>started</strong> "
            f"the <strong>{phase_name}</strong> phase for this request and will update "
            f"further details here as soon as possible.</p>"
            f"<p>Thanks,</p>"
        )
    if action == 'completed':
        return (
            f"<p>Hello Team,</p>"
            f"<p>The <strong>{team_name}</strong> team has <strong>completed</strong> "
            f"the <strong>{phase_name}</strong> phase for this request.</p>"
            f"<p>Thanks,</p>"
        )
    raise ValueError(f"Unsupported phase action: {action!r}")


def _wrap_message_html(body_html: str) -> str:
    """Wrap a message body in a consistent HTML envelope for BoldDesk."""
    return (
        '<div style="font-family: \'Segoe UI\', Tahoma, Geneva, Verdana, sans-serif; '
        'color: #333; line-height: 1.6;">'
        f"{body_html}"
        '</div>'
    )


def _find_ticket_id_in_urls(urls_value, ticket_id: str) -> Optional[str]:
    """
    Return the first URL string inside ``urls_value`` that contains
    ``ticket_id`` (case-insensitive), or ``None`` if no such URL is
    present.

    The "Tickets / Links" field on a Feature is stored as a
    ``JSONField(default=list)`` whose elements are
    ``{"name": "...", "url": "https://..."}`` dicts. This helper
    tolerates the following shapes for ``urls_value``:

    * ``list[dict]`` — the canonical shape. Each dict's ``url`` (and
      its ``name``, for completeness) is scanned for the ticket id.
    * ``list[str]`` — legacy / defensive: bare URL strings.
    * ``str`` — comma-separated URLs (older rows that were never
      migrated into the JSONField shape).
    * ``None`` / empty — returns ``None`` immediately.

    The match is intentionally lenient: it ignores the link's
    ``name`` field so a link named anything ("Appsec Ticket",
    "VAPT Ticket", "Noc Ticket", ...) will still match as long as
    the URL itself contains the ticket id. This is exactly what we
    need for cross-name deduplication in the BoldDesk sync.
    """
    if urls_value in (None, '') or not ticket_id:
        return None

    needle = str(ticket_id).strip().lower()
    if not needle:
        return None

    if isinstance(urls_value, str):
        # Comma-separated string fallback for legacy rows.
        for piece in urls_value.split(','):
            if needle in piece.strip().lower():
                return piece.strip()
        return None

    if isinstance(urls_value, (list, tuple)):
        for item in urls_value:
            if isinstance(item, dict):
                url = item.get('url') or ''
                name = item.get('name') or ''
                if needle in str(url).lower() or needle in str(name).lower():
                    return str(url) or str(name)
            elif isinstance(item, str):
                if needle in item.lower():
                    return item
        return None

    # Unknown shape — best-effort string-coerce scan.
    try:
        if needle in str(urls_value).lower():
            return str(urls_value)
    except Exception:
        pass
    return None


class BoldDeskAPIClient:
    """
    Low-level BoldDesk API client for polling tickets and updating status.

    Can be constructed in two ways:

    * ``BoldDeskAPIClient()`` — uses the global ``BOLDDESK_API_KEY`` from the
      environment. This is what the scheduler / initial ingestion uses.
    * ``BoldDeskAPIClient.for_user(user)`` — uses ``UserProfile``-scoped
      credentials, falling back to the env token when the user has not
      registered a personal one. Used when a phase transition is being
      announced on behalf of a specific engineer.
    """

    def __init__(self, api_key: Optional[str] = None, domain: Optional[str] = None):
        # Always prefer Django settings which loads from .env via decouple.
        # Allow explicit overrides so per-user flows can swap credentials
        # without needing a fresh settings reload.
        self.api_key = api_key or getattr(settings, 'BOLDDESK_API_KEY', None)
        self.domain = (
            domain
            or getattr(settings, 'BOLDDESK_DOMAIN', 'vapt.bolddesk.com')
        )
        self.base_url = f"https://{self.domain}/api/v1"
        self._active_user_id: Optional[int] = None

        if not self.api_key:
            logger.error("BoldDesk API Key is missing. Check BOLDDESK_API_KEY in .env")

    # ------------------------------------------------------------------
    # Factory helpers
    # ------------------------------------------------------------------
    @classmethod
    def for_user(cls, user) -> 'BoldDeskAPIClient':
        """
        Build a client that authenticates as ``user`` when their profile
        holds a personal BoldDesk token; otherwise behaves like a
        default-constructed client.

        ``user`` may be a ``request.user`` (where ``is_authenticated`` is
        callable) or a plain ``User`` instance (e.g. from the ORM). In
        both cases we look up the related ``UserProfile`` directly.
        """
        api_key = None
        domain = None
        try:
            profile = user.profile if user and getattr(user, 'is_authenticated', False) else None
        except UserProfile.DoesNotExist:
            profile = None
        if profile is not None:
            api_key, domain = profile.get_bolddesk_credentials()

        client = cls(api_key=api_key, domain=domain)
        if user is not None and getattr(user, 'is_authenticated', False):
            client._active_user_id = user.id
        if profile is not None and profile.has_bolddesk_token():
            logger.info(
                "[BoldDesk] Using personal PAT for user_id=%s (domain=%s)",
                getattr(user, 'id', None), client.domain,
            )
        return client

    # ------------------------------------------------------------------
    # Low-level HTTP helpers
    # ------------------------------------------------------------------
    def _get_headers(self) -> Dict[str, str]:
        """Build request headers with authorization."""
        if not self.api_key:
            return {"Content-Type": "application/json"}

        return {
            "x-api-key": self.api_key,
            "Content-Type": "application/json"
        }

    def _handle_response(self, response: requests.Response, context: str = "") -> Optional[Dict]:
        """Handle API response and log errors."""
        try:
            if response.status_code == 200:
                return response.json()
            elif response.status_code == 401:
                logger.error(f"BoldDesk API Auth Error {context}: Invalid API key")
                return None
            elif response.status_code == 403:
                logger.error(f"BoldDesk API Permission Error {context}: {response.status_code}")
                return None
            elif response.status_code >= 500:
                logger.error(f"BoldDesk API Server Error {context}: {response.status_code}")
                return None
            else:
                logger.error(f"BoldDesk API Error {context}: {response.status_code} - {response.text}")
                return None
        except Exception as exc:
            logger.error(f"BoldDesk API Error parsing response {context}: {str(exc)}")
            return None

    def list_tickets(self, ticket_type: str = "NOC", status: str = "Open") -> List[Dict]:
        """
        Fetch tickets matching the filter criteria.
        
        Args:
            ticket_type: Type of ticket (e.g., 'NOC')
            status: Ticket status (e.g., 'Open')
            
        Returns:
            List of ticket dictionaries
        """
        try:
            # Note: BoldDesk API uses 'q=' parameter for search/filter queries
            # Filter for ticket type (type:75 = NOC) and status
            url = f"{self.base_url}/tickets?FilterId=1161"
            response = requests.get(url, headers=self._get_headers(), timeout=30)
            result = self._handle_response(response, f"list_tickets({ticket_type},{status})")
            
            if result and 'result' in result:
                tickets = result.get('result') or []
                # BoldDesk sometimes returns a non-list (e.g. dict) for
                # ``result``; only iterate when we actually have a list.
                if not isinstance(tickets, list):
                    logger.warning(
                        "[BoldDesk] list_tickets: 'result' is not a list (%s); treating as empty",
                        type(tickets).__name__,
                    )
                    return []
                return tickets
            return []
        except requests.RequestException as exc:
            logger.error(f"BoldDesk API Connection Error (list_tickets): {str(exc)}")
            return []

    def get_ticket(self, ticket_id: str) -> Optional[Dict]:
        """
        Fetch detailed information for a single ticket.
        
        Args:
            ticket_id: BoldDesk ticket ID
            
        Returns:
            Ticket dictionary or None
        """
        try:
            url = f"{self.base_url}/tickets/{ticket_id}"
            response = requests.get(url, headers=self._get_headers(), timeout=30)
            return self._handle_response(response, f"get_ticket({ticket_id})")
        except requests.RequestException as exc:
            logger.error(f"BoldDesk API Connection Error (get_ticket): {str(exc)}")
            return None

    def update_ticket(self, ticket_id: str, data: Dict) -> bool:
        """
        Update a ticket (status, comment, etc.).
        
        Args:
            ticket_id: BoldDesk ticket ID
            data: Dictionary with fields to update
            
        Returns:
            True if successful, False otherwise
        """
        try:
            url = f"{self.base_url}/tickets/{ticket_id}/update_fields"
            response = requests.put(url, headers=self._get_headers(), json=data, timeout=30)
            result = self._handle_response(response, f"update_ticket({ticket_id})")
            return result is not None
        except requests.RequestException as exc:
            logger.error(f"BoldDesk API Connection Error (update_ticket): {str(exc)}")
            return False

    def add_comment(self, ticket_id: str, comment_text: str) -> bool:
        """
        Add a comment/reply to a ticket.
        
        Args:
            ticket_id: BoldDesk ticket ID
            comment_text: Comment text
            
        Returns:
            True if successful, False otherwise
        """
        try:
            # POST /api/v1/tickets/{ticketId}/replies - Add reply to ticket
            # Reference: https://developer.bolddesk.com/api#tag/Tickets/operation/tickets#reply-ticket
            url = f"{self.base_url}/tickets/{ticket_id}/updates"
            data = {"description": comment_text}
            response = requests.post(url, headers=self._get_headers(), json=data, timeout=30)
            result = self._handle_response(response, f"add_comment({ticket_id})")
            return result is not None
        except requests.RequestException as exc:
            logger.error(f"BoldDesk API Connection Error (add_comment): {str(exc)}")
            return False


class BoldDeskSyncService:
    """
    High-level BoldDesk sync service.
    Handles feature creation, alias resolution, deduplication, and field mapping.
    """

    def __init__(self, triggered_by: str = 'scheduler'):
        self.client = BoldDeskAPIClient()
        self.triggered_by = triggered_by
        self.log: Optional[BoldDeskSyncLog] = None
        self.config: Optional[BoldDeskSyncSchedule] = None

    def execute_sync(self) -> BoldDeskSyncLog:
        """
        Execute the full BoldDesk sync workflow.
        
        Returns:
            BoldDeskSyncLog object with results
        """
        self.log = BoldDeskSyncLog.objects.create(
            triggered_by=self.triggered_by,
            status='running'
        )

        try:
            self.config = BoldDeskSyncSchedule.get_or_create_default()

            if not self.client.api_key:
                raise ValueError("BOLDDESK_API_KEY not configured in environment")

            # 1. Fetch tickets from BoldDesk
            logger.info("[BoldDesk] Starting sync - fetching tickets...")
            tickets = self.client.list_tickets(ticket_type='NOC', status='Open')
            # Defensive: BoldDesk occasionally returns ``None`` or a
            # non-iterable for ``result`` (e.g. when the filter returns
            # no rows). Normalise here so the rest of the flow always
            # sees a list.
            if not isinstance(tickets, list):
                logger.warning(
                    "[BoldDesk] list_tickets returned %s; coercing to empty list",
                    type(tickets).__name__,
                )
                tickets = []
            self.log.tickets_processed = len(tickets)
            
            if not tickets:
                logger.info("[BoldDesk] No NOC tickets with Open status found")
                self.log.status = 'success'
                self.log.message = "No new tickets to process"
                return self._finalize_log()

            # 2. Process each ticket
            features_created = 0
            errors = 0

            for ticket in tickets:
                try:
                    if self._process_ticket(ticket):
                        features_created += 1
                except Exception as exc:
                    logger.error(f"[BoldDesk] Error processing ticket {ticket.get('id')}: {str(exc)}")
                    errors += 1

            # 3. Update log with results
            self.log.features_created = features_created
            self.log.errors = errors
            self.log.status = 'success'
            self.log.message = f"Processed {self.log.tickets_processed} tickets, created {features_created} features"

        except Exception as exc:
            logger.error(f"[BoldDesk] Sync Error: {str(exc)}")
            self.log.status = 'failed'
            self.log.message = str(exc)
            self.log.errors = 1

        return self._finalize_log()

    def _finalize_log(self) -> BoldDeskSyncLog:
        """Finalize and save the sync log."""
        self.log.finished_at = timezone.now()
        self.log.save()
        return self.log

    def update_ticket_status(self, ticket_id: str, status_name: str) -> bool:
        """
        Public method to update BoldDesk ticket status.
        Used for bi-directional sync (Phase 9).
        """
        try:
            # Note: status_name is no longer used directly as we are hardcoding statusId for now
            # as per user requirement to match exactly { "fields": { "statusId": "1002" } }
            return self.client.update_ticket(ticket_id, {
                "fields": {
                    "statusId": "1002"
                }
            })
        except Exception as exc:
            logger.error(f"[BoldDesk] Failed to update ticket status for {ticket_id}: {str(exc)}")
            return False

    def add_comment(self, ticket_id: str, comment_text: str) -> bool:
        """
        Public method to add a comment to a BoldDesk ticket.
        Used for bi-directional sync (Phase 9).
        """
        try:
            return self.client.add_comment(ticket_id, comment_text)
        except Exception as exc:
            logger.error(f"[BoldDesk] Failed to add comment to ticket {ticket_id}: {str(exc)}")
            return False

    # ------------------------------------------------------------------
    # Phase-transition announcer (per-user token aware)
    # ------------------------------------------------------------------
    def announce_phase_transition(
        self,
        review: Review,
        action: str,
        actor: Optional[object] = None,
    ) -> bool:
        """
        Post a phase-start / phase-complete announcement on the BoldDesk
        ticket linked to ``review.feature`` using ``actor``'s personal
        BoldDesk PAT token when available, falling back to the global
        env token.

        Args:
            review: The SSDLC ``Review`` whose status just changed.
            action: Either ``"started"`` or ``"completed"``.
            actor: Optional Django ``User`` (typically ``review.assigned_to``
                or the request user). Used purely to look up the token.

        Returns:
            True when the comment was posted successfully, False otherwise.
            No exception is raised — failures are logged so that the
            signal-driven review save never blocks on BoldDesk API issues.
        """
        if action not in {'started', 'completed'}:
            logger.error(
                "[BoldDesk] announce_phase_transition: invalid action %r for review %s",
                action, getattr(review, 'id', '?'),
            )
            return False

        # 1. Resolve the ticket mapping
        try:
            mapping = review.feature.bolddesk_mapping
        except BoldDeskFeatureMapping.DoesNotExist:
            logger.debug(
                "[BoldDesk] No BoldDesk mapping for feature %s — skipping phase announcement.",
                getattr(review.feature, 'id', '?'),
            )
            return False

        # 2. Build a token-aware client.
        # Prefer the assigned engineer; fall back to the explicit actor
        # (request user) and finally the env token.
        token_user = getattr(review, 'assigned_to', None) or actor
        client = BoldDeskAPIClient.for_user(token_user)

        # 3. Build the message.
        team_name = review.team.name if review.team_id else 'Security'
        phase_name = review.sdlc_phase.name if review.sdlc_phase_id else 'review'
        body = _build_phase_message(team_name=team_name, phase_name=phase_name, action=action)
        comment_html = _wrap_message_html(body)

        # 4. Post the comment. We never raise — BoldDesk outages must
        # not block the underlying review save.
        try:
            success = client.add_comment(mapping.bolddesk_ticket_id, comment_html)
            if success:
                logger.info(
                    "[BoldDesk] Posted %s announcement for review %s (ticket %s) using %s",
                    action,
                    review.id,
                    mapping.bolddesk_ticket_id,
                    'personal PAT' if token_user and getattr(token_user, 'profile', None)
                    and token_user.profile.has_bolddesk_token() else 'env token',
                )
            else:
                logger.warning(
                    "[BoldDesk] Failed to post %s announcement for review %s (ticket %s)",
                    action, review.id, mapping.bolddesk_ticket_id,
                )
            return success
        except Exception as exc:
            logger.error(
                "[BoldDesk] Exception while posting %s announcement for review %s: %s",
                action, review.id, exc,
            )
            return False

    def _process_ticket(self, ticket: Dict) -> bool:
        """
        Process a single BoldDesk ticket and create corresponding SSDLC Feature.
        
        Args:
            ticket: BoldDesk ticket dictionary
            
        Returns:
            True if feature was created, False otherwise
        """
        ticket_id = ticket.get('ticketId') or ticket.get('id')
        subject = ticket.get('title') or ticket.get('subject', '').strip()

        if not ticket_id or not subject:
            logger.warning("[BoldDesk] Ticket missing required fields (id or subject)")
            return False

        # 1. Check for deduplication (feature name starts with ticket ID)
        feature_name = f"{ticket_id} - {subject}"
        if Feature.objects.filter(name__startswith=f"{ticket_id} -").exists():
            logger.info(f"[BoldDesk] Ticket {ticket_id} already processed (feature exists)")
            return False

        # 1b. Cross-name deduplication via the "Tickets / Links" field.
        # A feature can be associated with the same ticket via its
        # ``urls`` JSONField (the "Tickets / Links" UI field) even when
        # its ``name`` does not start with the ticket id. The link can
        # be stored under any name (e.g. "Appsec Ticket", "VAPT Ticket",
        # "Noc Ticket", etc.) — we only care that the ticket id appears
        # somewhere in the URL. We iterate ``feature.urls`` defensively
        # to support the older ``[{"name":..., "url":...}, ...]`` list
        # shape as well as the bare comma-separated-string shape used
        # in some legacy rows.
        ticket_id_str = str(ticket_id)
        duplicate_via_link = self._feature_links_to_ticket(ticket_id_str)
        if duplicate_via_link:
            matched_url = _find_ticket_id_in_urls(duplicate_via_link.urls, ticket_id_str)
            logger.info(
                "[BoldDesk] Ticket %s already linked to existing feature %s "
                "via the 'Tickets / Links' field (matched link: %s). Skipping.",
                ticket_id_str,
                duplicate_via_link.name,
                matched_url or f"<contains ticket id {ticket_id_str}>",
            )
            return False

        try:
            # 2. Get full ticket details (we may have only partial info)
            full_ticket = self.client.get_ticket(ticket_id)
            if not full_ticket:
                logger.warning(f"[BoldDesk] Could not fetch full details for ticket {ticket_id}")
                full_ticket = ticket

            # 3. Map fields
            feature_data = self._map_ticket_to_feature(full_ticket, ticket_id)
            if not feature_data:
                logger.error(f"[BoldDesk] Failed to map ticket {ticket_id} to feature")
                return False

            # 4. Create Feature
            project = feature_data.pop('project')
            release = feature_data.pop('release', None)

            feature = Feature.objects.create(
                project=project,
                release=release,
                **feature_data
            )
            logger.info(f"[BoldDesk] Created feature: {feature.name}")

            # 4b. Sync Release.category from the Feature's release_type
            # ------------------------------------------------------------------
            # BoldDesk carries the release category on the ticket as
            # ``cf_release_type`` (numeric id: 95=major, 96=minor,
            # 97=hotfix). The Feature stores that as ``Feature.release_type``
            # and we propagate it to ``Release.category`` here so the
            # Release Manager / Release Planner show the correct
            # category badge. Latest-wins policy: each sync tick
            # overwrites the Release.category. When the ticket has no
            # ``cf_release_type`` value (or it's an unknown id) we
            # keep the existing Release.category untouched.
            # ------------------------------------------------------------------
            if release is not None:
                new_category = bolddesk_release_type_id_to_category(
                    feature.release_type
                )
                if new_category and release.category != new_category:
                    logger.info(
                        "[BoldDesk] Updating Release %s category: %s -> %s "
                        "(from Feature %s release_type=%s)",
                        release.id, release.category, new_category,
                        feature.id, feature.release_type,
                    )
                    release.category = new_category
                    release.save(update_fields=['category', 'updated_at'])

            # 5. Create Feature ↔ Ticket mapping
            bolddesk_url = f"https://{self.client.domain}/agent/tickets/{ticket_id}"
            BoldDeskFeatureMapping.objects.create(
                feature=feature,
                bolddesk_ticket_id=str(ticket_id),
                bolddesk_ticket_url=bolddesk_url
            )

            # 6. Update BoldDesk ticket
            self._update_bolddesk_after_creation(ticket_id, feature)

            # 7. Create sub tickets (Future)

            # check if VAPT involvement is required based on custom fields
            custom_fields = full_ticket.get('customFields', {})
            
            def get_raw_cf_value(field_code):
                if isinstance(custom_fields, dict):
                    val = custom_fields.get(field_code)
                    if isinstance(val, (list, tuple)):
                        # BoldDesk multi-select fields return a list of objects like [{'id': 79, 'name': '...'}]
                        return [str(item.get('id')) if isinstance(item, dict) else str(item) for item in val]
                    if isinstance(val, dict):
                        return val.get('value') or val.get('name') or ''
                    if isinstance(val, bool):
                        return val
                    return str(val or '').strip()
                return ''

            # VAPT logic: any "yes" in specific fields OR build link present OR specific change types
            vapt_indicators = [
                'cf_is_prd_or_spec_created_for_this_change',
                'cf_created_or_modified_any_architecture_or_data_flow',
                'cf_Endpoint_Created_Or_Modified'
            ]
            
            def is_truthy(val):
                if isinstance(val, bool):
                    return val
                if isinstance(val, str):
                    return val.lower() in ['yes', 'true', '1']
                return False

            has_yes_field = any(is_truthy(get_raw_cf_value(f)) for f in vapt_indicators if not isinstance(get_raw_cf_value(f), list))
            has_build_link = bool(get_raw_cf_value('cf_build_link'))

            # ------------------------------------------------------------------
            # NEW: read cf_type_of_change using the helpers built up by
            # ``_map_ticket_to_feature`` (we re-extract here so this block
            # stays self-contained and the decision can be unit-tested
            # against the raw ticket).
            # ------------------------------------------------------------------
            raw_toc = get_raw_cf_value('cf_type_of_change')
            if isinstance(raw_toc, list):
                type_of_change_id_list = [str(x).strip() for x in raw_toc if str(x).strip()]
            elif isinstance(raw_toc, str) and raw_toc:
                # Could be a single id ("79") or comma-separated ids
                type_of_change_id_list = [p.strip() for p in raw_toc.split(',') if p.strip()]
            else:
                type_of_change_id_list = []

            type_of_change_set = set(type_of_change_id_list)

            # ------------------------------------------------------------------
            # Decision rules (per stakeholder sign-off)
            # ------------------------------------------------------------------
            # 1. AppSec reviews are created only when cf_type_of_change has
            #    any of {Code Changes (79), New component/repo (88),
            #    New product (89)}.
            # 2. VAPT reviews are eligible for ALL change types — but
            #    skipped specifically when cf_type_of_change is "Code
            #    Changes" (79) AND cf_feature_type is "Minor Changes"
            #    (which already maps to complexity='micro' elsewhere).
            # 3. 3rd party / Dependency changes (94) require the OSL
            #    approval URL to be appended to the VAPT Development phase
            #    review (handled in ``_create_team_review``).
            # 4. As a safety net, the historical "yes" / build-link /
            #    is_specific_change inputs are still honoured: if the
            #    type_of_change is empty (e.g. the field was just added
            #    to BoldDesk and the ticket pre-dates the new field) the
            #    VAPT path still triggers via the legacy vapt_indicators.
            # ------------------------------------------------------------------
            type_of_change_set_appsec = type_of_change_set & APPSEC_TYPE_OF_CHANGE_IDS
            type_of_change_set_vapt = type_of_change_set & VAPT_TYPE_OF_CHANGE_IDS

            # When cf_type_of_change is populated, use ONLY the new rules.
            # When it is empty / absent, fall back to the legacy vapt_indicators
            # logic so older tickets are not silently dropped.
            if type_of_change_set:
                IsAppSec = bool(type_of_change_set_appsec)
                # VAPT-specific exemption: code changes on a "Minor Changes"
                # feature do NOT need a VAPT review.
                feature_type_bd_for_vapt = get_raw_cf_value('cf_feature_type')
                is_minor_changes = (
                    isinstance(feature_type_bd_for_vapt, str)
                    and feature_type_bd_for_vapt.strip().lower() == 'minor changes'
                )
                code_changes_only = type_of_change_set == {'79'}
                skip_vapt_for_minor_code = code_changes_only and is_minor_changes
                IsVAPT = bool(type_of_change_set_vapt) and not skip_vapt_for_minor_code
            else:
                # Legacy path: any yes / build link / specific change type
                # => VAPT. Specific-change check keeps the old behaviour
                # so we don't accidentally stop reviewing previously-flagged
                # tickets.
                legacy_specific_change_ids = {'81', '82', '88', '89'}
                is_specific_change = bool(type_of_change_set & legacy_specific_change_ids)
                IsVAPT = has_yes_field or has_build_link or is_specific_change
                # Without cf_type_of_change, AppSec is governed by the old
                # IsFeature flag (preserved below).
                IsAppSec = False

            IsFeature = False
            feature_type = get_raw_cf_value('cf_feature_type')
            if feature_type == 'Feature':
                IsFeature = True

            # When cf_type_of_change is absent, fall back to the original
            # IsAppSec / IsFeature gating that was used in the previous
            # version of this file.
            if not type_of_change_set and IsFeature:
                IsAppSec = True

            # OSL approval URL — extracted once so we can pass it down
            # to ``_create_team_review`` when needed.
            osl_approval_url = (get_raw_cf_value('cf_osl_approval') or '').strip()
            needs_osl_url = (
                bool(type_of_change_set & OSL_APPROVAL_TYPE_OF_CHANGE_IDS)
                and bool(osl_approval_url)
            )

            # # 8. Create Requirements Reviews
            # appsec_custom_fields = [
            #     'cf_ai_security_scan_report',
            #     'cf_appsec_pentesting_requirement_docs',
            #     'cf_architecture_security_review_appsec',
            #     'cf_endpoint_list'
            # ]
            
            # VAPT_custom_fields = [
            #     'cf_requirement_risk_agent_20',
            #     'cf_sar_agent_2a',
            #     'cf_threatmodeling_agent_2b',
            #     'cf_build_link'
            # ]

            # Define Phase-wise field mappings
            #
            # The VAPT Development phase entry is special: it is the
            # carrier for the OSL approval URL block (see
            # ``_create_team_review`` and ``_build_osl_approval_html``)
            # that is required when ``cf_type_of_change`` contains the
            # 3rd-party / Dependency id (94). Because the OSL URL
            # itself is the only relevant "data" for this phase, the
            # entry's ``fields`` list is empty and the review-creation
            # loop below uses ``inject_osl_for_this_review`` as a
            # second creation condition so the review is created
            # whenever ``needs_osl_url`` is True.
            phase_mappings = []
            if IsFeature:
                phase_mappings = [
                    {'team': 'AppSec', 'phase': 'Design phase', 'fields': ['cf_architecture_security_review_appsec'], 'description': ''},
                    {'team': 'AppSec', 'phase': 'Development', 'fields': ['cf_ai_security_scan_report'], 'description': ''},
                    {'team': 'AppSec', 'phase': 'Testing phase', 'fields': ['cf_appsec_pentesting_requirement_docs', 'cf_endpoint_list'], 'description': ''},
                    {'team': 'VAPT', 'phase': 'Requirement', 'fields': ['cf_requirement_risk_agent_20'], 'description': ''},
                    {'team': 'VAPT', 'phase': 'Design phase', 'fields': ['cf_sar_agent_2a', 'cf_threatmodeling_agent_2b'], 'description': ''},
                    {'team': 'VAPT', 'phase': 'Development', 'fields': [], 'description': ''},
                    {'team': 'VAPT', 'phase': 'Testing phase', 'fields': ['cf_build_link', 'cf_endpoint_list'], 'description': ''},
                ]
            else:
                phase_mappings = [
                {'team': 'AppSec', 'phase': 'Development', 'fields': ['cf_ai_security_scan_report'], 'description': feature_data['description']},
                {'team': 'AppSec', 'phase': 'Testing phase', 'fields': ['cf_endpoint_list'], 'description': ''}
            ]

            # Create other reviews if relevant custom fields are populated
            for mapping in phase_mappings:
                team_alias = mapping['team']
                # Check if team is involved for this ticket
                if (team_alias == 'AppSec' and IsAppSec) or (team_alias == 'VAPT' and IsVAPT):
                    # if not IsFeature and mapping['phase'] == 'Development':
                    #     self._create_team_review(
                    #         feature=feature,
                    #         team_alias=team_alias,
                    #         phase_name=mapping['phase'],
                    #         ticket_data=full_ticket,
                    #         relevant_fields=mapping['fields'],
                    #         custom_description =
                    #     )
                    #     continue

                    # OSL URL only applies to VAPT Development phase and
                    # only when cf_type_of_change contains 94 (3rd party /
                    # Dependency changes). The block is appended to the
                    # existing review description by ``_create_team_review``.
                    inject_osl_for_this_review = bool(
                        needs_osl_url
                        and team_alias == 'VAPT'
                        and mapping['phase'] == 'Development'
                    )

                    if mapping['description'] != '':
                        self._create_team_review(
                            feature=feature,
                            team_alias=team_alias,
                            phase_name=mapping['phase'],
                            ticket_data=full_ticket,
                            relevant_fields=mapping['fields'],
                            custom_description = mapping['description'],
                            osl_approval_url=osl_approval_url if inject_osl_for_this_review else '',
                        )
                        continue
                    # Check if any associated fields have data
                    has_data = any(get_raw_cf_value(f) for f in mapping['fields'])
                    # Special case: the VAPT Development phase has no
                    # associated custom field — its sole purpose is to
                    # carry the OSL approval URL block. When
                    # ``needs_osl_url`` is true we MUST create the review
                    # even though ``has_data`` is False, otherwise the
                    # OSL block has nowhere to live.
                    if has_data or inject_osl_for_this_review:
                        self._create_team_review(
                            feature=feature,
                            team_alias=team_alias,
                            phase_name=mapping['phase'],
                            ticket_data=full_ticket,
                            relevant_fields=mapping['fields'],
                            osl_approval_url=osl_approval_url if inject_osl_for_this_review else '',
                        )

            return True

        except Exception as exc:
            logger.error(f"[BoldDesk] Error creating feature for ticket {ticket_id}: {str(exc)}")
            return False

    def _create_team_review(self, feature: Feature, team_alias: str, phase_name: str, ticket_data: dict, relevant_fields: list, custom_description: str = "", osl_approval_url: str = "") -> Optional[Review]:
        """
        Creates an unassigned review for a specific team and phase.

        Args:
            feature: The SSDLC Feature object
            team_alias: The alias or name of the team
            phase_name: The name of the SDLC phase
            ticket_data: BoldDesk ticket dictionary
            relevant_fields: List of custom field keys to include in description
            custom_description: Optional custom HTML description. If provided, overrides default auto-generation.
            osl_approval_url: Optional BoldDesk ``cf_osl_approval`` URL.
                When non-empty, a styled HTML block pointing to this URL
                is appended to the review's ``input_details``. Per
                stakeholder requirement this is used for 3rd party /
                Dependency changes (cf_type_of_change=94) on the VAPT
                Development phase review. The value is intentionally NOT
                persisted on the Feature — it lives only inside the
                review's input_details.
        """
        try:
            # 1. Resolve Team (with alias resolution)
            resolved_team_name = self._resolve_alias('team', team_alias, team_alias)
            team = Team.objects.filter(name=resolved_team_name, is_active=True).first()
            if not team:
                # Fallback to direct name if alias didn't match
                team = Team.objects.filter(name=team_alias, is_active=True).first()

            if not team:
                logger.error(f"[BoldDesk] Could not find team: {team_alias} (resolved: {resolved_team_name})")
                return None

            # 2. Resolve SDLC Phase
            phase = SDLCPhase.objects.filter(name=phase_name, is_active=True).first()
            if not phase:
                logger.error(f"[BoldDesk] Could not find SDLC Phase: {phase_name}")
                return None

            # 3. Build Description (HTML)
            if custom_description:
                description = custom_description
            else:
                # Original logic for building description from ticket data
                custom_fields = ticket_data.get('customFields', {})
                
                def get_f_val(code):
                    if not isinstance(custom_fields, dict): return ""
                    val = custom_fields.get(code, '')
                    if isinstance(val, dict):
                        return val.get('name') or val.get('value') or ''
                    return str(val).strip()

                html_content = ""
                
                if team_alias == 'AppSec':
                    if phase_name == 'Design phase':
                        doc_url = get_f_val('cf_architecture_security_review_appsec')
                        if doc_url:
                            html_content = f"""
                            <p>The Development team has completed the <strong>Architecture Security Review</strong>.</p>
                            <p><strong>Action required:</strong> Please validate the architectural changes and design specifications provided in the document below:</p>
                            <div style="margin: 10px 0; padding: 10px; background: #f0f7ff; border-left: 4px solid #0078d4;">
                                <a href="{doc_url}" target="_blank" style="color: #0078d4; text-decoration: underline; font-weight: bold;">
                                    📄 View Architecture Review Document
                                </a>
                            </div>
                            """
                    elif phase_name == 'Development':
                        report_url = get_f_val('cf_ai_security_scan_report')
                        if report_url:
                            html_content = f"""
                            <p>The Development team has completed the <strong>AI-based source code scanning</strong> for this feature.</p>
                            <p><strong>Action required:</strong> Please review the identified findings and validation status in the attached report:</p>
                            <div style="margin: 10px 0; padding: 10px; background: #f0f7ff; border-left: 4px solid #0078d4;">
                                <a href="{report_url}" target="_blank" style="color: #0078d4; text-decoration: underline; font-weight: bold;">
                                    🔍 View AI Security Scan Report
                                </a>
                            </div>
                            """
                    elif phase_name == 'Testing phase':
                        # AppSec Testing phase: review the Pentesting Requirements + endpoint list
                        pentest_url = get_f_val('cf_appsec_pentesting_requirement_docs')
                        endpoints = get_f_val('cf_endpoint_list')
                        
                        if pentest_url:
                            html_content += f"""
                            <p>The Development team has shared the <strong>Pentesting Requirement Documentation</strong>.</p>
                            <div style="margin: 10px 0; padding: 10px; background: #f0f7ff; border-left: 4px solid #0078d4;">
                                <a href="{pentest_url}" target="_blank" style="color: #0078d4; text-decoration: underline; font-weight: bold;">
                                    📄 View Pentesting Requirements
                                </a>
                            </div>
                            """
                        if endpoints:
                            html_content += f"""
                            <div style="margin-top: 15px;">
                                <strong>📍 Targeted Endpoints:</strong>
                                <pre style="background: #f4f4f4; padding: 10px; border-radius: 4px; overflow-x: auto; border: 1px solid #ddd; margin-top: 5px;">{endpoints}</pre>
                            </div>
                            """
                
                elif team_alias == 'VAPT':
                    if phase_name == 'Requirement':
                        risk_url = get_f_val('cf_requirement_risk_agent_20')
                        if risk_url:
                            html_content = f"""
                            <p>The Development team has executed the <strong>Requirement Risk Agent</strong> assessment.</p>
                            <p><strong>Action required:</strong> Please analyze the generated risk profile and proceed with requirement validation:</p>
                            <div style="margin: 10px 0; padding: 10px; background: #f0f7ff; border-left: 4px solid #0078d4;">
                                <a href="{risk_url}" target="_blank" style="color: #0078d4; text-decoration: underline; font-weight: bold;">
                                    📊 View Requirement Risk Analysis
                                </a>
                            </div>
                            """
                    elif phase_name == 'Design phase':
                        sar_url = get_f_val('cf_sar_agent_2a')
                        tm_url = get_f_val('cf_threatmodeling_agent_2b')
                        
                        if sar_url:
                            html_content += f"""
                            <p>The <strong>SAR (Security Assessment Report) Agent</strong> run is complete.</p>
                            <div style="margin-bottom: 10px; padding: 10px; background: #f0f7ff; border-left: 4px solid #0078d4;">
                                <a href="{sar_url}" target="_blank" style="color: #0078d4; text-decoration: underline; font-weight: bold;">
                                    📄 View SAR Agent Report
                                </a>
                            </div>
                            """
                        if tm_url:
                            html_content += f"""
                            <p>The <strong>Threat Modeling Assessment</strong> has been documented.</p>
                            <div style="margin-bottom: 10px; padding: 10px; background: #f0f7ff; border-left: 4px solid #0078d4;">
                                <a href="{tm_url}" target="_blank" style="color: #0078d4; text-decoration: underline; font-weight: bold;">
                                    🛡️ View Threat Modeling Report
                                </a>
                            </div>
                            """
                    elif phase_name == 'Testing phase':
                        build_link = get_f_val('cf_build_link')
                        endpoints = get_f_val('cf_endpoint_list')
                        
                        if build_link:
                            html_content += f"""
                            <p>A build has been provided for <strong>DAST (Dynamic Application Security Testing)</strong>.</p>
                            <div style="margin-bottom: 15px; padding: 10px; background: #f0f7ff; border-left: 4px solid #0078d4;">
                                <a href="{build_link}" target="_blank" style="color: #0078d4; text-decoration: underline; font-weight: bold;">
                                    🚀 Access Test Build / Environment
                                </a>
                            </div>
                            """
                        if endpoints:
                            html_content += f"""
                            <div>
                                <strong>🌐 Endpoint Details for Scanning:</strong>
                                <pre style="background: #f4f4f4; padding: 10px; border-radius: 4px; overflow-x: auto; border: 1px solid #ddd; margin-top: 5px;">{endpoints}</pre>
                            </div>
                            """
                    elif phase_name == 'Development':
                        # VAPT Development phase review. This phase has
                        # no associated custom field — its sole purpose
                        # is to carry the OSL approval URL block when
                        # the ticket's ``cf_type_of_change`` flags a
                        # 3rd-party / Dependency change. We emit a
                        # short intro paragraph here so the auto-
                        # generated description is not empty before
                        # the OSL block is appended further down.
                        html_content = """
                        <p>The Development team has flagged this change as a <strong>3rd-party / Dependency change</strong> that requires <strong>Open-Source License (OSL) approval</strong> before the implementation can proceed.</p>
                        <p><strong>Action required:</strong> Please review the OSL approval documentation linked below, validate the third-party dependency against the project's open-source policy, and update the review status accordingly.</p>
                        """

                if not html_content:
                    # Fallback if no specific template matched
                    field_details = []
                    for field_code in relevant_fields:
                        val = get_f_val(field_code) or "Not provided"
                        field_details.append(f"<li><strong>{field_code}:</strong> {val}</li>")
                    html_content = f"<p>Security Review Details:</p><ul>{''.join(field_details)}</ul>"

                description = f"""
                <div style="font-family: 'Segoe UI', Arial, sans-serif; line-height: 1.6; color: #333;">
                    {html_content}
                    <hr style="border: 0; border-top: 1px solid #eee; margin: 20px 0;">
                    <p style="font-size: 0.9em; color: #666;">
                        <em>This task was automatically generated from BoldDesk data. Please check if these details are sufficient for security validation.</em>
                    </p>
                </div>
                """

            # ------------------------------------------------------------------
            # Append the OSL approval URL block when one was supplied.
            # This is used by the VAPT Development phase review when the
            # ticket's cf_type_of_change is "3rd party / Dependency
            # changes" (id 94) — see ``_process_ticket`` for the gating
            # logic. The block is appended verbatim below the existing
            # description so reviewers see it right next to the rest of
            # the auto-generated context.
            # ------------------------------------------------------------------
            if osl_approval_url:
                osl_block = self._build_osl_approval_html(osl_approval_url)
                if '</div>' in description:
                    description = description.replace(
                        '</div>',
                        f'{osl_block}</div>',
                        1,
                    )
                else:
                    # Defensive: description is not wrapped — append a
                    # fresh block at the end so we never lose the link.
                    description = f'{description}{osl_block}'
                logger.info(
                    "[BoldDesk] Appended OSL approval URL to %s review for %s",
                    phase.name, team.name,
                )

            # 4. Create Review (Unassigned by default as assigned_to is Nullable)
            review = Review.objects.create(
                feature=feature,
                team=team,
                sdlc_phase=phase,
                input_details=description,
                status='open',
                created_by_bolddesk_sync=True  # Mark as BoldDesk-created for ADO signal
            )

            logger.info(f"[BoldDesk] Created {phase.name} review for {team.name}")
            return review

        except Exception as exc:
            logger.error(f"[BoldDesk] Failed to create review for {team_alias}: {str(exc)}")
            return None

    def _feature_links_to_ticket(self, ticket_id: str) -> Optional['Feature']:
        """
        Return the first existing Feature whose ``urls`` JSONField
        (the "Tickets / Links" field in the UI) contains ``ticket_id``
        anywhere in any of its link URLs, or ``None`` if no such
        feature exists.

        The match is intentionally case-insensitive and ignores the
        ``name`` portion of each link — the same ticket can be stored
        under any link name (e.g. "Appsec Ticket", "VAPT Ticket",
        "Noc Ticket", "Pentest Ticket", "SAST Ticket"...) and we want
        to catch all of them so the BoldDesk sync does not create
        duplicate Features.

        The check is also tolerant of the older comma-separated-string
        shape that some pre-JSONField rows may still hold.
        """
        if not ticket_id:
            return None

        candidate_ticket_id = str(ticket_id).strip()
        if not candidate_ticket_id:
            return None

        # ``Feature.urls`` is a JSONField(list). We only need to
        # inspect the list once per feature, so iterate the queryset
        # in a streaming fashion. The typical portal has at most a
        # few thousand Features, so the cost is acceptable.
        for feature in Feature.objects.exclude(urls__isnull=True).only('id', 'name', 'urls'):
            if _find_ticket_id_in_urls(feature.urls, candidate_ticket_id):
                return feature
        return None

    def _map_ticket_to_feature(self, ticket: Dict, ticket_id: str) -> Optional[Dict]:
        """
        Map BoldDesk ticket fields to SSDLC Feature fields.
        Applies alias resolution and field transformations.
        
        Args:
            ticket: Full BoldDesk ticket dictionary
            ticket_id: BoldDesk ticket ID (for reference)
            
        Returns:
            Feature data dictionary ready for creation, or None if critical fields missing
        """
        # Extract raw ticket fields
        subject = ticket.get('title', '').strip()
        description = ticket.get('description', '').strip()
        
        # Based on debug session, customFields is a dictionary or list where keys/values are strings
        custom_fields = ticket.get('customFields', {})
        
        def get_cf_value(field_code):
            # If custom_fields is a dictionary where field_code is the key
            if isinstance(custom_fields, dict):
                val = custom_fields.get(field_code, '')
                if isinstance(val, dict):
                    return val.get('name') or val.get('value') or ''
                return str(val).strip()

            # Fallback for list of strings (direct match)
            if isinstance(custom_fields, list):
                for field in custom_fields:
                    if field == field_code:
                         # If it's just a list of strings, we can't get more info without more context
                         # But user debug says field itself has the value or is the code
                         return field
            return ''

        def get_cf_raw(field_code):
            """Return the raw picklist value for a BoldDesk custom field.

            Unlike ``get_cf_value`` (which resolves dicts to their
            human-readable ``name``), this returns the value as-is
            (``dict`` / ``list`` / ``str`` / ``int``) so callers that
            need the numeric ``id`` (e.g. for ``cf_release_type``,
            ``cf_app_type``) can extract it without losing the
            underlying structure.
            """
            if isinstance(custom_fields, dict):
                return custom_fields.get(field_code, '')
            if isinstance(custom_fields, list):
                # customFields list-shape: [field, field, ...] where each
                # element might be the field code itself or a dict that
                # contains it. Caller has to know the shape — we return
                # the first element that *looks like* a match.
                for field in custom_fields:
                    if isinstance(field, dict) and field.get('code') == field_code:
                        return field
                    if field == field_code:
                        return field
            return ''

        product_platform = get_cf_value('cf_productplatform')
        feature_type_bd = get_cf_value('cf_feature_type')
        priority_bd = ticket.get('priority', {}).get('description', '') if isinstance(ticket.get('priority'), dict) else ticket.get('Priority', '').strip()
        release_version = get_cf_value('cf_release_version')
        planned_release_date_str = get_cf_value('cf_planned_release_date')

        # ------------------------------------------------------------------
        # NEW custom fields (cf_release_type, cf_app_type, cf_type_of_change)
        # ------------------------------------------------------------------
        # These are stored on the Feature using the BoldDesk numeric IDs
        # (e.g. '95' for Major Release, '98' for Web Application) so they
        # can be displayed verbatim on the feature detail page and queried
        # later if needed.
        #
        # ``cf_type_of_change`` is the most important one — it drives which
        # team(s) the sync creates reviews for.  We handle both the
        # single-select (string) and multi-select (list of {id, name}
        # dicts) BoldDesk shapes.
        #
        # NOTE: For cf_release_type / cf_app_type we MUST read the raw
        # picklist value (dict / list / string) here — ``get_cf_value``
        # resolves dicts down to the human-readable ``name`` (e.g.
        # "Web Application", 16 chars) which would overflow the
        # CharField(max_length=20) on Feature. We need the numeric
        # ``id`` (e.g. '98') instead.
        release_type_bd = get_cf_raw('cf_release_type')
        app_type_bd = get_cf_raw('cf_app_type')

        def _extract_first_id(value) -> str:
            """Return the BoldDesk numeric id for a single-select value.

            ``value`` may arrive as:
              * ``dict`` — ``{'id': 95, 'name': 'Web Application'}``
              * ``str`` / ``int`` — a bare id, e.g. ``'95'`` or ``95``
              * ``list`` — BoldDesk sometimes flattens single-selects
                into a 1-element list of dicts.

            We always return the trimmed string form of the id, and
            fall back to ``''`` if no id can be extracted so we never
            silently store a label like 'Web Application' (16 chars,
            which overflows the CharField).
            """
            if value in (None, ''):
                return ''
            if isinstance(value, dict):
                raw_id = value.get('id') or value.get('value') or ''
                return str(raw_id).strip()
            if isinstance(value, (list, tuple)):
                for item in value:
                    candidate = _extract_first_id(item)
                    if candidate:
                        return candidate
                return ''
            return str(value).strip()

        def _extract_id_list(value) -> list:
            """Return a list of numeric ids for a (multi-)select value."""
            if value in (None, ''):
                return []
            if isinstance(value, list):
                ids = []
                for item in value:
                    if isinstance(item, dict):
                        item_id = item.get('id') or item.get('value')
                        if item_id in (None, ''):
                            continue
                        ids.append(str(item_id).strip())
                    else:
                        s = str(item).strip()
                        if s:
                            ids.append(s)
                return ids
            s = str(value).strip()
            if not s:
                return []
            # Comma-separated string is also a valid shape if BoldDesk
            # ever flattens a multi-select.
            return [p.strip() for p in s.split(',') if p.strip()]

        release_type_id = _extract_first_id(release_type_bd)
        app_type_id = _extract_first_id(app_type_bd)
        type_of_change_ids = _extract_id_list(get_cf_value('cf_type_of_change'))
        type_of_change_csv = ','.join(type_of_change_ids)

        if not subject:
            logger.error(f"[BoldDesk] Ticket {ticket_id} missing subject")
            return None

        # 1. Resolve Project (with alias fallback)
        project = self._resolve_project(product_platform)
        if not project:
            logger.error(f"[BoldDesk] Could not resolve project for ticket {ticket_id}")
            return None

        # 2. Resolve Feature Type (with alias)
        resolved_feature_type = self._resolve_alias('feature_type', feature_type_bd, 'Feature')

        # 3. Resolve Severity (with alias)
        resolved_severity = self._resolve_alias('severity', priority_bd, 'Medium')

        # 4. Determine Complexity (conditional on Feature Type)
        complexity = self._determine_complexity(feature_type_bd)

        # 5. Handle Release (create if not exists)
        # ------------------------------------------------------------------
        # We use ``version_normalized`` for the lookup so that variants
        # like 'V16.1' / 'v16.1' / '16.1' from different tickets all
        # resolve to the same Release row. The normalized value is
        # also set on the model via ``Release.save()`` so the DB-side
        # UniqueConstraint on (project, version_normalized) is upheld
        # even when callers pass a different raw version string.
        # ------------------------------------------------------------------
        release = None
        if release_version:
            normalized = normalize_release_version(release_version)
            try:
                release = Release.objects.get(
                    project=project,
                    version_normalized=normalized,
                )
            except Release.DoesNotExist:
                release = Release.objects.create(
                    project=project,
                    version=release_version,
                    planned_release_date=self._parse_datetime(planned_release_date_str),
                )

        # 6. Build URLs list with BoldDesk ticket link
        bolddesk_url = f"https://{self.client.domain}/agent/tickets/{ticket_id}"
        urls_list = [
            {"name": "Noc Ticket", "url": bolddesk_url}
        ]

        # 7. Assemble Feature data
        feature_name = f"{ticket_id} - {subject}"

        feature_data = {
            'name': feature_name,
            'description': description,
            'project': project,
            'release': release,
            'feature_type': resolved_feature_type,
            'severity': resolved_severity,
            'complexity': complexity,
            'is_noc_feature': True,
            'status': 'draft',
            'planned_start_date': None,
            'planned_release_date': self._parse_datetime(planned_release_date_str),
            'urls': urls_list,
            # NEW: BoldDesk custom field mirrors
            'release_type': release_type_id,
            'app_type': app_type_id,
            'type_of_change': type_of_change_csv,
        }

        return feature_data

    def _resolve_project(self, product_platform_value: str) -> Optional[Project]:
        """
        Resolve BoldDesk Product/Platform to SSDLC Project.

        Lookup order (no auto-creation — the project must already exist
        and be linked, otherwise an error is logged and ``None`` is
        returned so the ticket can be skipped):
            1. Per-project ``ProjectAlias`` rows (case- and
               whitespace-insensitive). The admin can add these from the
               Project detail page in the web UI.
            2. The legacy JSON alias map on ``BoldDeskSyncSchedule``
               (kept for backwards compatibility with the global
               configuration screen).
            3. Exact name match on the Project table.

        If nothing matches, an explicit ``logger.error`` is emitted with
        the offending value AND a hint to add an alias — the sync will
        not silently invent a new project.
        """
        from core.models import ProjectAlias  # local import to avoid cycles

        if not product_platform_value:
            # Fallback to first active project
            project = Project.objects.filter(is_active=True).first()
            if project:
                logger.info(f"[BoldDesk] No Product/Platform specified, using default: {project.name}")
                return project
            logger.error(
                "[BoldDesk] No active projects available and the ticket has "
                "no Product/Platform value. Configure at least one active "
                "Project before running the sync."
            )
            return None

        # 1. Per-project alias table (preferred — managed from the
        #    Project detail page). Case- and whitespace-insensitive.
        alias_project = ProjectAlias.find_project(product_platform_value)
        if alias_project is not None:
            if not alias_project.is_active:
                logger.error(
                    "[BoldDesk] Alias %r points to inactive Project %r. "
                    "Either re-activate the Project or update/remove the "
                    "alias from the Project detail page. Skipping ticket.",
                    product_platform_value, alias_project.name,
                )
                return None
            logger.info(
                "[BoldDesk] Resolved project %r via ProjectAlias -> %r",
                product_platform_value, alias_project.name,
            )
            return alias_project

        # 2. Legacy alias map on the global BoldDeskSyncSchedule.
        resolved_value = self._resolve_alias('project', product_platform_value)
        if resolved_value != product_platform_value:
            product_platform_value = resolved_value

        # 3. Exact name lookup on the Project table.
        project = Project.objects.filter(name=product_platform_value, is_active=True).first()
        if project:
            return project

        # Nothing matched. Do NOT auto-create. Emit a clear, actionable
        # error so the operator can either:
        #   * create the Project in the SSDLC portal, OR
        #   * add a ProjectAlias on the appropriate existing Project
        #     from the Project detail page.
        logger.error(
            "[BoldDesk] Could not resolve Product/Platform value %r to any "
            "active Project. The sync will NOT auto-create a Project for "
            "this ticket. To fix, either: (1) create a Project with this "
            "exact name, or (2) add a ProjectAlias on the matching Project "
            "from the Project detail page. See Docs/BoldDesk_Integration_"
            "rough_spec.md for the alias workflow.",
            product_platform_value,
        )
        return None

    def _resolve_alias(self, alias_type: str, bolddesk_value: str, default: str = None) -> str:
        """
        Resolve a BoldDesk value to SSDLC value using alias mappings.
        
        Args:
            alias_type: 'project', 'feature_type', or 'severity'
            bolddesk_value: Source value from BoldDesk
            default: Default value if not found
            
        Returns:
            Resolved SSDLC value or original/default
        """
        if not bolddesk_value or not self.config:
            return default or bolddesk_value

        alias_mappings = self.config.alias_mappings or {}
        mappings_for_type = alias_mappings.get(alias_type, [])

        for mapping in mappings_for_type:
            if mapping.get('bolddesk_value', '').lower() == bolddesk_value.lower():
                return mapping.get('ssdlc_value', bolddesk_value)

        # No alias found
        return default or bolddesk_value

    @staticmethod
    def _build_osl_approval_html(osl_url: str) -> str:
        """
        Build a styled HTML snippet that points at the BoldDesk
        ``cf_osl_approval`` URL.

        The block matches the visual style of the rest of the
        auto-generated review body (left blue border, padding, monospace
        link). Returned string is meant to be appended INSIDE the
        existing ``<div style="font-family: ...">`` wrapper — it does
        not include its own outer ``<div>`` so it inherits the parent
        styles cleanly.
        """
        # Escape the URL for safe HTML embedding. The link's visible
        # text is the raw URL, which is fine because bolddesk URLs are
        # always https and short enough to read.
        from django.utils.html import escape
        safe_url = escape(osl_url)
        return (
            '<div style="margin-top: 18px; padding: 12px 14px; '
            'background: #fff7e6; border: 1px solid #f0c674; '
            'border-left: 5px solid #d9822b; border-radius: 4px;">'
            '<p style="margin: 0 0 6px 0; font-weight: 600; color: #8a4b08;">'
            '<i class="fas fa-shield-alt" style="margin-right: 6px;"></i>'
            'OSL Approval Required (3rd party / Dependency changes)'
            '</p>'
            '<p style="margin: 0 0 8px 0; color: #5a3700;">'
            'This change introduces a new third-party dependency. Please '
            'review the OSL approval documentation and update the review '
            'status accordingly.'
            '</p>'
            f'<a href="{safe_url}" target="_blank" rel="noopener noreferrer" '
            'style="display: inline-block; background: #d9822b; color: #fff; '
            'padding: 8px 16px; text-decoration: none; border-radius: 4px; '
            'font-weight: 600;">'
            '🔗 Open OSL Approval Document'
            '</a>'
            '<p style="margin: 8px 0 0 0; font-size: 0.85em; color: #6b4500; '
            'word-break: break-all;">'
            f'<em>{safe_url}</em>'
            '</p>'
            '</div>'
        )

    def _determine_complexity(self, feature_type_bd: str) -> str:
        """
        Determine complexity based on BoldDesk Feature Type.
        Set once at creation, never updated.
        
        Args:
            feature_type_bd: BoldDesk Feature Type value
            
        Returns:
            Complexity value ('micro', 'mini', 'medium', 'large', 'big', 'giant')
        """
        if not feature_type_bd:
            return 'medium'

        feature_type_bd_lower = feature_type_bd.lower()

        if 'minor' in feature_type_bd_lower or 'change' in feature_type_bd_lower:
            return 'micro'
        elif feature_type_bd_lower == 'feature':
            return 'medium'
        else:
            return 'medium'  # Default fallback

    def _parse_datetime(self, date_str: str) -> Optional[datetime]:
        """
        Parse datetime string to Django datetime object.
        Handles multiple formats.
        
        Args:
            date_str: Date string from BoldDesk
            
        Returns:
            Datetime object or None
        """
        if not date_str:
            return None

        formats = [
            '%Y-%m-%dT%H:%M:%S',
            '%Y-%m-%d %H:%M:%S',
            '%Y-%m-%d',
            '%d/%m/%Y',
            '%m/%d/%Y',
        ]

        for fmt in formats:
            try:
                dt = datetime.strptime(date_str.split('T')[0], '%Y-%m-%d')
                return timezone.make_aware(dt)
            except ValueError:
                continue

        logger.warning(f"[BoldDesk] Could not parse date: {date_str}")
        return None

    def _update_bolddesk_after_creation(self, ticket_id: str, feature: Feature) -> None:
        """
        Update BoldDesk ticket after SSDLC Feature creation.
        - Add comment with Feature link
        - Set ticket status to 'in-queue'
        
        Args:
            ticket_id: BoldDesk ticket ID
            feature: Created Feature object
        """
        try:
            # Build feature URL
            feature_url = f"http://{settings.ALLOWED_HOSTS[0] if settings.ALLOWED_HOSTS else 'localhost:8000'}/features/{feature.id}/"

            # Add acknowledgement comment with HTML formatting
            comment_text = f"""
            <div style="font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; color: #333; line-height: 1.6;">
                <p>Hello Team,</p>
                <p>We have successfully received your <strong>NOC request</strong>. A corresponding feature record has been created in our governance portal for tracking:</p>
                <p style="margin: 15px 0;">
                    <a href="{feature_url}" style="background-color: #0078d4; color: white; padding: 10px 20px; text-decoration: none; border-radius: 4px; display: inline-block;">
                        View SSDLC Feature Detail
                    </a>
                </p>
                <p>Our team will validate the request and update further details here as soon as possible.</p>
                <br>
                <p>Regards,<br>
                <strong>Application Security Team</strong></p>
            </div>
            """
            self.client.add_comment(ticket_id, comment_text)

            # Update ticket status to 'in-queue'
            self.client.update_ticket(ticket_id, {
                "fields": {
                    "statusId": "1002"
                }
            })
            logger.info(f"[BoldDesk] Updated ticket {ticket_id}: status → in-queue")

        except Exception as exc:
            logger.warning(f"[BoldDesk] Could not update ticket {ticket_id}: {str(exc)}")


def execute_bolddesk_sync(triggered_by: str = 'scheduler') -> BoldDeskSyncLog:
    """
    Public function to execute BoldDesk sync.
    Used by both scheduler and manual triggers.

    Args:
        triggered_by: 'scheduler' or username for manual trigger

    Returns:
        BoldDeskSyncLog object
    """
    service = BoldDeskSyncService(triggered_by=triggered_by)
    return service.execute_sync()


# ----------------------------------------------------------------------------
# Module-level helpers — convenient for signal / view callers
# ----------------------------------------------------------------------------
def announce_phase_started(review: Review, actor=None) -> bool:
    """
    Post a "{team} has started the {phase}" comment on the linked
    BoldDesk ticket. Uses the assigned engineer's personal PAT when
    available, otherwise falls back to the env token.

    Designed to be called from a ``post_save`` signal. Never raises.
    """
    try:
        service = BoldDeskSyncService(triggered_by='phase-signal')
        return service.announce_phase_transition(review, action='started', actor=actor)
    except Exception as exc:
        logger.error(
            "[BoldDesk] announce_phase_started: unexpected error for review %s: %s",
            getattr(review, 'id', '?'), exc,
        )
        return False


def announce_phase_completed(review: Review, actor=None) -> bool:
    """
    Post a "{team} has completed the {phase}" comment on the linked
    BoldDesk ticket. Uses the assigned engineer's personal PAT when
    available, otherwise falls back to the env token.

    Designed to be called from a ``post_save`` signal. Never raises.
    """
    try:
        service = BoldDeskSyncService(triggered_by='phase-signal')
        return service.announce_phase_transition(review, action='completed', actor=actor)
    except Exception as exc:
        logger.error(
            "[BoldDesk] announce_phase_completed: unexpected error for review %s: %s",
            getattr(review, 'id', '?'), exc,
        )
        return False
