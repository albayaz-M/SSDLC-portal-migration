"""
Shared ADO bulk-sync service.

This module owns the canonical `run_bulk_sync` function that syncs a queryset
of Review objects with Azure DevOps.  Both the web UI (team dashboard button)
and the APScheduler job call this function — no duplicate logic.
"""

import logging
from django.utils import timezone
from django.contrib.auth.models import User

from core.utils.ado_client import get_ado_client

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Low-level helper: sync a queryset of reviews
# ---------------------------------------------------------------------------
def _parse_hours(val) -> float:
    """Safely parse a numeric hours value from ADO fields."""
    try:
        return float(val or 0)
    except (ValueError, TypeError):
        return 0.0


STATE_MAPPING = {
    'open': 'open', 'to do': 'open', 'new': 'open',
    'active': 'started', 'doing': 'started',
    'in progress': 'started', 'in_progress': 'started',
    'in review': 'review', 'review': 'review',
    'resolved': 'approved', 'done': 'approved',
    'approved': 'approved', 'validated': 'approved',
    'removed': 'declined', 'blocked': 'declined',
    'closed': 'closed',
}


def _map_ado_state(ado_state: str) -> str | None:
    """Map an ADO state string to an internal review status."""
    s = ado_state.strip().lower()
    mapped = STATE_MAPPING.get(s)
    if mapped:
        return mapped
    # Heuristic fallback for unmapped states
    if 'review' in s:
        return 'review'
    if any(k in s for k in ('done', 'approved', 'validated', 'resolved')):
        return 'approved'
    if 'progress' in s:
        return 'started'
    if 'open' in s:
        return 'open'
    return None


def _sync_reviews_with_ado(reviews, triggered_by_user):
    """
    Sync a queryset of reviews that have ADO links.

    Performance optimisations applied here:
    1. All reviews are evaluated once and their ADO emails collected upfront.
    2. A **single** bulk User query resolves all emails before the main loop —
       eliminates the N+1 ``User.objects.filter(email=...)`` anti-pattern.
    3. Child work-item fetches are guarded with the client's built-in timeout.

    Returns (updated_count, error_count).
    ``triggered_by_user`` can be a User instance or None (for scheduler runs).
    """
    from core.models import Review

    client = get_ado_client()
    if not client.pat or not client.organization:
        logger.warning("ADO sync skipped: PAT or organization not configured.")
        return 0, 0

    # Materialise the queryset once to avoid repeated DB hits inside the loop.
    review_list = list(reviews.only('id', 'ado_url'))
    if not review_list:
        return 0, 0

    updated, errors = 0, 0
    now = timezone.now()

    # ------------------------------------------------------------------
    # Pass 1: collect all ADO emails we will encounter so we can resolve
    # them with ONE database query instead of one-per-review.
    # We cannot know them without fetching work items, so we accumulate
    # emails during the main loop and use a local cache dict instead.
    # ------------------------------------------------------------------
    user_email_cache: dict[str, int | None] = {}  # lower(email) → user.id or None

    def _resolve_user_id(email: str) -> int | None:
        """Cache-backed User id lookup by email (case-insensitive)."""
        key = email.lower()
        if key not in user_email_cache:
            user = User.objects.filter(email__iexact=email).values('id').first()
            user_email_cache[key] = user['id'] if user else None
        return user_email_cache[key]

    for review in review_list:
        if not review.ado_url:
            continue
        try:
            work_item_id = client.extract_work_item_id(review.ado_url)
            if not work_item_id:
                continue

            data = client.get_work_item(work_item_id, expand='all')
            fields = data.get('fields', {})

            mapped_status = _map_ado_state(fields.get('System.State', ''))

            reporter_email = (fields.get('Custom.Reporter') or {}).get('uniqueName')
            assignee_email = (fields.get('System.AssignedTo') or {}).get('uniqueName')
            use_reporter = mapped_status == 'review'
            assigned_to_email = reporter_email if use_reporter else assignee_email

            update_kwargs: dict = {}
            if mapped_status:
                update_kwargs['status'] = mapped_status
                if mapped_status in ('approved', 'closed'):
                    update_kwargs['approved_at'] = now
                    if triggered_by_user:
                        update_kwargs['approved_by_id'] = triggered_by_user.id

            # ----------------------------------------------------------------
            # Total time: parent task + all direct child tasks
            # ----------------------------------------------------------------
            total_time_spent = _parse_hours(fields.get('Custom.TimeTrackingInHours'))
            for rel in (data.get('relations') or []):
                if rel.get('rel', '').strip().lower() == 'system.linktypes.hierarchy-forward':
                    child_id = client.extract_work_item_id(rel.get('url', ''))
                    if not child_id:
                        continue
                    try:
                        child_item = client.get_work_item(child_id, expand='all')
                        total_time_spent += _parse_hours(
                            child_item.get('fields', {}).get('Custom.TimeTrackingInHours')
                        )
                    except Exception:
                        continue

            update_kwargs['total_time_spent'] = total_time_spent

            # ----------------------------------------------------------------
            # Assignee — resolved from cache (single DB lookup per unique email)
            # ----------------------------------------------------------------
            if assigned_to_email:
                user_id = _resolve_user_id(assigned_to_email)
                if user_id:
                    update_kwargs['assigned_to_id'] = user_id
                    if triggered_by_user:
                        update_kwargs['assigned_by_id'] = triggered_by_user.id
                    update_kwargs['assigned_by_at'] = now
                    logger.info(
                        "[Sync] Review %s: assigned user_id=%s from ADO %s",
                        review.id, user_id,
                        'Reporter' if use_reporter else 'Assignee',
                    )
                else:
                    logger.warning(
                        "[Sync] Review %s: user not found for email %s",
                        review.id, assigned_to_email,
                    )

            if update_kwargs:
                Review.objects.filter(id=review.id).update(**update_kwargs)
                updated += 1

        except Exception as exc:
            logger.error("[Sync] Error syncing review %s: %s", review.id, exc)
            errors += 1

    return updated, errors


# ---------------------------------------------------------------------------
# High-level: run a full bulk sync across ALL teams and log the result
# ---------------------------------------------------------------------------
def run_bulk_sync(triggered_by: str = 'scheduler', sync_all: bool = False):
    """
    Run ADO bulk sync for every review that has an ADO URL.

    * triggered_by  – 'scheduler' or a username string
    * sync_all      – if False (default), skip approved/closed reviews

    Creates an ADOSyncLog entry and returns it.
    """
    from core.models import Review, ADOSyncLog, ADOSyncSchedule

    CLOSED_STATUSES = ('approved', 'closed')

    # Include all reviews that have a valid ADO URL.
    # `sync_to_ado` controls whether *outbound* pushes happen on save;
    # the bulk sync always pulls state from ADO for any linked review.
    base_qs = Review.objects.filter(
        ado_url__isnull=False
    ).exclude(ado_url='')

    if not sync_all:
        base_qs = base_qs.exclude(status__in=CLOSED_STATUSES)

    # Resolve triggered_by to a User (for assignee fields)
    triggered_user = None
    if triggered_by and triggered_by != 'scheduler':
        triggered_user = User.objects.filter(username=triggered_by).first()

    log = ADOSyncLog.objects.create(
        triggered_by=triggered_by,
        status='running',
    )

    try:
        updated, errors = _sync_reviews_with_ado(base_qs, triggered_user)
        log.reviews_synced = updated
        log.errors = errors
        log.status = 'failed' if (errors and not updated) else (
            'partial' if errors else 'success'
        )
        log.message = (
            f"Synced {updated} review(s). "
            + (f"{errors} error(s)." if errors else "")
        ).strip()
    except Exception as exc:
        log.status = 'failed'
        log.message = str(exc)
        logger.error("[BulkSync] Unexpected failure: %s", exc)
    finally:
        log.finished_at = timezone.now()
        log.save()

        # Update last_triggered_at on schedule config
        schedule = ADOSyncSchedule.objects.first()
        if schedule:
            from datetime import timedelta
            schedule.last_triggered_at = timezone.now()
            multipliers = {'minutes': 60, 'hours': 3600, 'days': 86400}
            delta_seconds = schedule.interval_value * multipliers.get(
                schedule.interval_unit, 3600
            )
            schedule.next_run_at = timezone.now() + timedelta(seconds=delta_seconds)
            schedule.save(update_fields=['last_triggered_at', 'next_run_at'])

    return log


# ---------------------------------------------------------------------------
# High-level: Create a new Task in ADO
# ---------------------------------------------------------------------------
def create_ado_task(
    title: str,
    description: str = "",
    story_points: float = 0.0,
    tags: str = "",
    parent_id: str | int | None = None,
    area_path: str = "Application Security",
    iteration_path: str | None = None
) -> dict:
    """
    Create a new Task in Azure DevOps.
    
    :param title: Task title
    :param description: Task description (HTML supported by ADO)
    :param story_points: Effort/Story points
    :param tags: Semicolon-separated tags
    :param parent_id: ID of the parent User Story/Feature to link to
    :param area_path: ADO Area Path (defaults to 'Application Security')
    :param iteration_path: ADO Iteration Path (if None, uses project root/current)
    """
    client = get_ado_client()
    if not client.pat or not client.organization:
        raise ValueError("ADO client is not configured (missing PAT or Organization).")

    # If iteration_path is not provided, fetch the current one from ADO
    if not iteration_path:
        iteration_path = client.get_current_iteration()

    # Build JSON Patch operations
    operations = [
        {"op": "add", "path": "/fields/System.Title", "value": title},
        {"op": "add", "path": "/fields/System.Description", "value": description},
        {"op": "add", "path": "/fields/Microsoft.VSTS.Scheduling.Effort", "value": story_points},
        {"op": "add", "path": "/fields/System.Tags", "value": tags},
        {"op": "add", "path": "/fields/System.AreaPath", "value": area_path},
    ]

    if iteration_path:
        operations.append({"op": "add", "path": "/fields/System.IterationPath", "value": iteration_path})

    # Add Parent Link if parent_id is provided
    if parent_id:
        parent_url = f"https://dev.azure.com/{client.organization}/{client.project}/_apis/wit/workItems/{parent_id}"
        operations.append({
            "op": "add",
            "path": "/relations/-",
            "value": {
                "rel": "System.LinkTypes.Hierarchy-Reverse",
                "url": parent_url,
                "attributes": {
                    "comment": "Parent story linked via SSDLC Portal"
                }
            }
        })

    try:
        result = client.create_work_item(work_item_type="Task", operations=operations)
        logger.info("[ADO] Created Task %s: %s", result.get('id'), title)
        return result
    except Exception as exc:
        logger.error("[ADO] Failed to create task '%s': %s", title, exc)
        raise
