"""
Signal handlers for the Microsoft Teams Adaptive Card notifier.

Wires three business events to the ``TeamsNotifier``:

* ``Release`` is created (manually or from the BoldDesk sync)
* ``Feature`` is created (manually or from the BoldDesk sync)
* ``Feature.status`` transitions into a "closed" status
  (``approved`` or ``released``)

All three triggers schedule the actual HTTP send via
``transaction.on_commit`` so a rolled-back save never spams Teams.
The dispatcher itself catches every exception internally
(see ``TeamsNotifier.send_event``), so the notifier can never break
the request lifecycle that triggered the event.

This module is imported once from ``core.apps.CoreConfig.ready`` so
the signal connections are established exactly once during Django
startup.
"""

from __future__ import annotations

import logging

from django.db import transaction
from django.db.models.signals import post_save, pre_save
from django.dispatch import receiver

from .models import Feature, Release
from .services.teams_webhook import (
    FEATURE_CLOSED_STATUSES,
    TeamsNotifier,
    feature_closed_context,
    feature_created_context,
    release_created_context,
)

logger = logging.getLogger(__name__)


# Lazy singleton so signal handlers don't re-build the wrapper on every
# event. ``TeamsNotifier`` is stateless, so a single shared instance is
# safe and cheap.
_notifier_singleton: TeamsNotifier | None = None


def _get_notifier() -> TeamsNotifier:
    global _notifier_singleton
    if _notifier_singleton is None:
        _notifier_singleton = TeamsNotifier()
    return _notifier_singleton


def _safe_send(event_type: str, context: dict) -> None:
    """
    Schedule a Teams notification to fire **after** the current DB
    transaction commits. ``TeamsNotifier.send_event`` already handles
    its own error logging, so this helper is intentionally thin.
    """
    notifier = _get_notifier()

    def _do_send():
        try:
            notifier.send_event(event_type, context)
        except Exception as exc:  # pragma: no cover - defensive
            logger.error(
                '[Teams] Unexpected error dispatching %s: %s',
                event_type, exc,
            )

    # ``on_commit`` is a no-op outside a transaction (it runs
    # immediately), so this is safe to use from management commands,
    # tests, and shell sessions alike.
    transaction.on_commit(_do_send)


# ============================================================================
# Release created
# ============================================================================
@receiver(post_save, sender=Release)
def notify_release_created(sender, instance, created, **kwargs):
    """
    Fire a *release_created* Adaptive Card whenever a new Release row
    is inserted — whether that came from the web UI, the admin, or the
    BoldDesk sync service. Updates to an existing release are
    intentionally ignored (no "release updated" event is part of the
    product spec yet).
    """
    if not created:
        return

    # ``instance`` is a freshly-inserted Release; building the context
    # requires no extra queries because ``instance.project`` is a
    # cached FK and ``instance.planned_release_date`` is a local
    # field. We wrap the build in a try/except so a misbehaving
    # context-builder can never break the surrounding save().
    try:
        context = release_created_context(instance)
    except Exception as exc:
        logger.error(
            '[Teams] Failed to build release_created context for %s: %s',
            getattr(instance, 'id', '?'), exc,
        )
        return

    _safe_send('release_created', context)


# ============================================================================
# Feature created
# ============================================================================
@receiver(post_save, sender=Feature)
def notify_feature_created(sender, instance, created, **kwargs):
    """
    Fire a *feature_created* Adaptive Card whenever a new Feature row
    is inserted. As with Release, both the manual and the
    BoldDesk-driven creation paths are covered because they both
    funnel through ``Feature.objects.create(...)``.
    """
    if not created:
        return

    try:
        context = feature_created_context(instance)
    except Exception as exc:
        logger.error(
            '[Teams] Failed to build feature_created context for %s: %s',
            getattr(instance, 'id', '?'), exc,
        )
        return

    _safe_send('feature_created', context)


# ============================================================================
# Feature closed
# ============================================================================
# We use ``pre_save`` to capture the *previous* status onto the
# instance itself (``_teams_previous_status``) so that ``post_save``
# can compare old vs new without re-querying the DB. The DB re-query
# approach is broken because by the time ``post_save`` fires the row
# has already been written, so the SELECT returns the *new* status
# and a real change looks like a no-op.
#
# A custom attribute name (``_teams_previous_status``) is used so
# there is zero risk of collision with anything Django or
# simple-history sets on the instance.
# ============================================================================
_PREV_STATUS_ATTR = '_teams_previous_status'


@receiver(pre_save, sender=Feature)
def _capture_feature_previous_status(sender, instance, **kwargs):
    """
    ``pre_save`` runs BEFORE the UPDATE is issued. Fetch the current
    DB row and stash its ``status`` on the in-memory instance so the
    matching ``post_save`` handler can detect a real status change.
    """
    # New rows have no previous status. Skip the DB roundtrip.
    if not getattr(instance, 'pk', None):
        setattr(instance, _PREV_STATUS_ATTR, None)
        return
    try:
        previous = Feature.objects.only('status').get(pk=instance.pk)
        setattr(instance, _PREV_STATUS_ATTR, previous.status)
    except Feature.DoesNotExist:
        # The row was deleted between model load and save — treat
        # as "no previous status" so the closed-notification handler
        # falls through to a sensible no-op.
        setattr(instance, _PREV_STATUS_ATTR, None)


@receiver(post_save, sender=Feature)
def notify_feature_closed(sender, instance, created, **kwargs):
    """
    Fire a *feature_closed* Adaptive Card when an existing Feature
    transitions its ``status`` into one of ``FEATURE_CLOSED_STATUSES``
    (``approved`` or ``released``). The previous status was stashed
    onto the instance by ``_capture_feature_previous_status`` so a
    "no-op" save with the same status does not re-fire the
    notification.

    Per the product decision (see project discussion) the close
    notification is NOT debounced — every transition into a closed
    state posts a fresh card. If a re-open + close cycle is
    undesirable in the future, the easy add-on is a boolean
    ``Feature.teams_close_notified_at`` flag toggled here.
    """
    if created:
        return

    new_status = getattr(instance, 'status', None)
    if new_status not in FEATURE_CLOSED_STATUSES:
        return

    previous_status = getattr(instance, _PREV_STATUS_ATTR, None)
    if previous_status == new_status:
        return

    try:
        context = feature_closed_context(instance)
    except Exception as exc:
        logger.error(
            '[Teams] Failed to build feature_closed context for %s: %s',
            getattr(instance, 'id', '?'), exc,
        )
        return

    _safe_send('feature_closed', context)
