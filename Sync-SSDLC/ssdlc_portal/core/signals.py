"""
Signal handlers for core app
Handles automatic audit logging and other business logic
"""

from django.db.models.signals import post_save, pre_save, post_delete
from django.dispatch import receiver
from django.contrib.auth.models import User
from django.utils import timezone
from .models import UserProfile, Review, AuditLog, Release, Feature
from .utils.ado_client import get_ado_client

# ============================================================================
# Release and Feature Synchronization Signals
# ============================================================================

@receiver(post_save, sender=Release)
def update_feature_dates_on_release_change(sender, instance, created, **kwargs):
    """
    When a Release is updated (especially its planned_release_date),
    automatically update all linked Features' planned_release_date.
    """
    if created:
        return

    # Update planned_release_date for all linked features
    # This fulfills the requirement: "if an existing release is changed,
    # it will automatically update to linked release properly"
    if instance.planned_release_date:
        instance.features.all().update(planned_release_date=instance.planned_release_date)


# ============================================================================
# Release lifecycle auto-derivation
# ----------------------------------------------------------------------------
# Lifecycle rules (see ``Release.recompute_lifecycle`` for the canonical
# ruleset):
#   * open         – no features, or all features still in pre-work status
#   * in_progress  – at least one feature has moved out of pre-work status
#   * closed       – every linked feature is approved/released
#
# A release the user has explicitly confirmed-closed
# (``lifecycle_confirmed_closed=True``) is *not* auto-reopened. The
# admin must clear the flag via the "Reopen" action / view.
# ============================================================================

@receiver(post_save, sender=Feature)
@receiver(post_delete, sender=Feature)
def recompute_release_lifecycle_on_feature_change(sender, instance, **kwargs):
    """
    When a feature is created, updated, or deleted, recompute the
    lifecycle of its parent release so the planner stays in sync.
    """
    release = None
    if hasattr(instance, 'release_id') and instance.release_id:
        release_id = instance.release_id
    else:
        release_id = None

    if release_id is None:
        return

    try:
        release = Release.objects.get(pk=release_id)
    except Release.DoesNotExist:
        return

    try:
        release.recompute_lifecycle(save=True)
    except Exception as exc:  # pragma: no cover - defensive
        import logging
        logging.getLogger(__name__).warning(
            "Failed to recompute lifecycle for release %s: %s",
            release_id, exc,
        )


# ============================================================================
# Azure DevOps Integration Signal
# ============================================================================

def sync_review_to_ado(review):
    """
    Sync Review status and details to Azure DevOps Work Item
    DEPRECATED: We now using one-way sync from ADO to SSDLC Portal
    """
    return


@receiver(post_save, sender=Review)
def handle_review_creation_ado_task(sender, instance, created, **kwargs):
    """
    Automatically create an ADO Task when a new AppSec review is created **by BoldDesk sync only**.
    
    This signal is only triggered for reviews created during BoldDesk sync process.
    Manual review creation will NOT trigger ADO task creation.
    """
    if not created:
        return
    
    # Only trigger ADO task creation for reviews created by BoldDesk sync
    if not instance.created_by_bolddesk_sync:
        return

    # Trigger only for AppSec team reviews
    if instance.team.name.strip().lower() == 'appsec':
        from core.services.ado_sync import create_ado_task
        from django.conf import settings
        import logging

        logger = logging.getLogger(__name__)
        phase_name = instance.sdlc_phase.name.strip().lower()
        
        # Story points and Parent IDs based on Phase instructions.
        # The "dfd" key from the original config has been removed because
        # the DFD phase was merged into "Testing phase" in the SSDLC
        # model. New reviews created with the sdlc_phase name "Testing
        # phase" will now match the "testing" key below.
        task_config = {
            'design': {'points': 0.25, 'parent': 771674},
            'development': {'points': 3, 'parent': 771675},
            'testing': {'points': 3, 'parent': 771676},
        }
        
        # Match phase name via substring
        config = None
        for key in task_config:
            if key in phase_name:
                config = task_config[key]
                break
        
        if config:
            try:
                title = f"Review: {instance.feature.name} - {instance.sdlc_phase.name}"
                description = instance.input_details or "No description provided."
                tags = instance.feature.project.name # Product name as tag
                
                result = create_ado_task(
                    title=title,
                    description=description,
                    story_points=config['points'],
                    tags=tags,
                    parent_id=config['parent']
                )
                
                # Save the ADO URL back to the review
                if result and 'id' in result:
                    ado_id = result['id']
                    org = getattr(settings, 'ADO_ORGANIZATION', 'Syncfusion-General')
                    proj = getattr(settings, 'ADO_PROJECT', 'Application Security')
                    ado_url = f"https://dev.azure.com/{org}/{proj}/_workitems/edit/{ado_id}"
                    
                    # Update without triggering signals again
                    Review.objects.filter(id=instance.id).update(ado_url=ado_url, sync_to_ado=True)
                    
                    # Trigger an immediate pull-sync to ensure the review is fully populated from ADO
                    try:
                        from core.services.ado_sync import _sync_reviews_with_ado
                        # sync_reviews_with_ado expects a queryset and a user
                        qs = Review.objects.filter(id=instance.id)
                        _sync_reviews_with_ado(qs, triggered_by_user=instance.created_by)
                        logger.info(f"[ADO] Initial sync completed for review {instance.id}")
                    except Exception as sync_exc:
                        logger.warning(f"Initial ADO sync failed for review {instance.id}: {str(sync_exc)}")
                    
            except Exception as ado_exc:
                logger.error(f"Failed to auto-create ADO task for AppSec review {instance.id}: {str(ado_exc)}")


@receiver(post_save, sender=Review)
def handle_review_ado_sync(sender, instance, created, **kwargs):
    """
    Trigger ADO sync on review save
    """
    # Only sync if status changed or it's new with ADO info
    sync_review_to_ado(instance)


# ============================================================================
# User Profile Creation Signal
# ============================================================================
@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """
    Automatically create UserProfile when a new User is created
    """
    if created:
        UserProfile.objects.get_or_create(user=instance)


@receiver(post_save, sender=User)
def save_user_profile(sender, instance, **kwargs):
    """
    Automatically save UserProfile when User is saved
    """
    try:
        instance.profile.save()
    except UserProfile.DoesNotExist:
        pass

from django.db.models.signals import post_delete, pre_save
from .models import Document

@receiver(post_delete, sender=Document)
def delete_file_on_document_delete(sender, instance, **kwargs):
    """
    Delete file from storage when Document object is deleted.
    """
    if instance.file_path:
        # save=False prevents model save loop
        instance.file_path.delete(save=False)


# ============================================================================
# Review Status Change Signal
# ============================================================================
@receiver(pre_save, sender=Review)
def log_review_status_change(sender, instance, **kwargs):
    """
    Log when review status changes
    """
    try:
        old_instance = Review.objects.get(pk=instance.pk)
        if old_instance.status != instance.status:
            # This will be logged via AuditLog after save
            pass
    except Review.DoesNotExist:
        pass


@receiver(post_save, sender=Review)
def create_audit_log_for_review(sender, instance, created, **kwargs):
    """
    Create audit log entry for review creation or status changes
    """
    try:
        if created:
            AuditLog.objects.create(
                entity_type='review',
                entity_id=str(instance.id),
                action='created',
                new_value={'status': instance.status},
                performed_by=instance.created_by,
            )
        else:
            # Check for changes in status and performance metrics
            try:
                # We need the most recent version before this save
                # simple-history already tracks this, but for AuditLog we check manually
                old_instance = Review.objects.get(pk=instance.pk)
                
                changed_data = {}
                previous_data = {}
                
                fields_to_track = [
                    'status', 'suspected_threats', 'tested_threats', 'findings_count',
                    'finding_critical', 'finding_high', 'finding_medium', 'finding_low', 'finding_info'
                ]
                
                for field in fields_to_track:
                    old_val = getattr(old_instance, field)
                    new_val = getattr(instance, field)
                    if old_val != new_val:
                        previous_data[field] = old_val
                        changed_data[field] = new_val
                
                if changed_data:
                    action = 'status_changed' if 'status' in changed_data else 'updated'
                    AuditLog.objects.create(
                        entity_type='review',
                        entity_id=str(instance.id),
                        action=action,
                        previous_value=previous_data,
                        new_value=changed_data,
                        performed_by=instance.assigned_to, # Default to assignee/performer
                    )
            except Review.DoesNotExist:
                pass
    except Exception as e:
        # Log error but don't fail the transaction
        import logging
        logger = logging.getLogger(__name__)
        logger.error(f"Error creating audit log for review: {str(e)}")


# ============================================================================
# BoldDesk Integration Signals (Phase 9)
# ============================================================================
@receiver(post_save, sender=None)  # Sender will be filtered inside via import
def sync_feature_status_to_bolddesk(sender, instance, created, **kwargs):
    """
    Phase 9: Bi-directional Sync.
    When a Feature status changes to 'in_progress', update the BoldDesk ticket.

    Uses ``BoldDeskAPIClient.for_user`` so the comment is attributed to the
    engineer who triggered the change, when they have registered a personal
    PAT in the Integrations page. Falls back to the shared env token when
    no personal token is available.
    """
    from core.models import Feature
    import logging

    if sender != Feature:
        return

    if created:
        return

    # Trigger only when status changes to 'in_progress'
    if instance.status == 'in_progress':

        from core.models_bolddesk import BoldDeskFeatureMapping
        from core.services.bolddesk_sync import (
            BoldDeskSyncService,
            BoldDeskAPIClient,
            BOLDDESK_STATUS_IN_PROGRESS,
        )
        try:
            # Check if this feature has a BoldDesk mapping
            mapping = BoldDeskFeatureMapping.objects.filter(feature=instance).first()

            # Check if it was already synced to avoid redundant API calls
            if mapping and not mapping.is_synced_back:
                logger = logging.getLogger(__name__)

                # Pick the first assigned engineer on the feature so their
                # personal PAT is used when available.
                first_assigned = (
                    Review.objects.filter(feature=instance, assigned_to__isnull=False)
                    .order_by('sdlc_phase__order_index')
                    .values_list('assigned_to', flat=True)
                    .first()
                )
                actor = None
                if first_assigned is not None:
                    from django.contrib.auth.models import User
                    actor = User.objects.filter(pk=first_assigned).first()

                client = BoldDeskAPIClient.for_user(actor)
                service = BoldDeskSyncService(triggered_by='signal')

                logger.info(
                    "Phase 9 Sync: Feature %s is now in_progress. "
                    "Updating BoldDesk ticket %s as user_id=%s...",
                    instance.name, mapping.bolddesk_ticket_id,
                    getattr(actor, 'id', None),
                )

                # Update status in BoldDesk
                success = client.update_ticket(mapping.bolddesk_ticket_id, {
                    "fields": {
                        "statusId": BOLDDESK_STATUS_IN_PROGRESS,
                    }
                })

                if success:
                    # Add informative comment with HTML formatting, attributed
                    # to the engineer's personal account when possible.
                    engineer_name = (
                        actor.get_full_name() or actor.username
                    ) if actor is not None else 'Application Security Team'
                    comment = f"""
                    <div style="font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; color: #333; border-left: 4px solid #f2c80f; padding-left: 15px; background-color: #fdfaf0; padding: 10px;">
                        <p><strong>Security Evaluation Started</strong></p>
                        <p>Hello Team, <strong>{engineer_name}</strong> from the Application Security Team has <strong>started validating</strong> the details for this request.</p>
                        <p>Current Status: <span style="color: #d83b01; font-weight: bold;">In Progress</span></p>
                        <p>Once the validation is completed, we will share the final assessment and further details here as soon as possible.</p>
                        <br>
                        <p>Thanks,</p>
                    </div>
                    """
                    service.add_comment(mapping.bolddesk_ticket_id, comment)

                    # Update mapping tracking fields
                    mapping.is_synced_back = True
                    mapping.synced_at = timezone.now()
                    mapping.save()
                    logger.info(
                        "Successfully synced 'in_progress' status to BoldDesk "
                        "ticket %s", mapping.bolddesk_ticket_id,
                    )
                else:
                    logger.error(
                        "Failed to update BoldDesk ticket %s for feature %s",
                        mapping.bolddesk_ticket_id, instance.uuid,
                    )

        except Exception as e:
            logger = logging.getLogger(__name__)
            logger.error(f"Error in Phase 9 BoldDesk sync: {str(e)}")


# ============================================================================
# BoldDesk Per-Phase Transition Signal
# ============================================================================
# When an individual (team, phase) Review transitions into a milestone status
# (started/in_progress or approved/closed), post a short message on the
# linked BoldDesk ticket attributed to the assigned engineer.
# ----------------------------------------------------------------------------
@receiver(post_save, sender=None)
def announce_review_phase_transition_on_bolddesk(sender, instance, created, **kwargs):
    """
    Review-level BoldDesk announcement.

    Fires whenever a ``Review`` row is saved and:
        * it was not created during the initial ticket ingestion
          (which would otherwise spam the customer with "started" messages
          before they have any context), AND
        * the status has actually changed to a recognised milestone, AND
        * the feature has a BoldDesk ticket mapping.

    The announcement is attributed to ``Review.assigned_to`` when set,
    otherwise to the user who last modified the row (``_history_user``
    from django-simple-history), otherwise to the env token.
    """
    from core.models import Review
    import logging

    if sender != Review:
        return

    # Only fire on existing rows that are actually changing status.
    if created:
        return

    try:
        old = Review.objects.get(pk=instance.pk)
    except Review.DoesNotExist:
        return

    if old.status == instance.status:
        return

    new_status = instance.status
    if new_status not in (
        'started', 'in_progress', 'approved', 'closed', 'declined'
    ):
        return

    # Lazy imports keep startup cost low and avoid circular deps.
    from core.services.bolddesk_sync import (
        announce_phase_started,
        announce_phase_completed,
        PHASE_START_STATUSES,
        PHASE_COMPLETE_STATUSES,
    )

    actor = (
        instance.assigned_to
        or getattr(instance, '_history_user', None)
        or None
    )

    if new_status in PHASE_START_STATUSES and old.status not in PHASE_START_STATUSES:
        announce_phase_started(instance, actor=actor)
    elif new_status in PHASE_COMPLETE_STATUSES and old.status not in PHASE_COMPLETE_STATUSES:
        announce_phase_completed(instance, actor=actor)


# ============================================================================
# BoldDesk Sync Schedule Signal
# ============================================================================
@receiver(post_save, sender=None)
def reschedule_bolddesk_on_config_save(sender, instance, **kwargs):
    """
    When BoldDeskSyncSchedule is saved, reschedule the background job
    """
    # Import here to avoid circular imports
    from core.models_bolddesk import BoldDeskSyncSchedule
    
    if sender == BoldDeskSyncSchedule:
        try:
            from core.scheduler import reschedule_from_bolddesk_config
            reschedule_from_bolddesk_config()
            import logging
            logger = logging.getLogger(__name__)
            logger.info("[Signal] BoldDesk sync schedule updated, rescheduling job...")
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"[Signal] Failed to reschedule BoldDesk sync: {str(e)}")


# Similarly, reschedule ADO on config save (in case it's missing)
@receiver(post_save, sender=None)
def reschedule_ado_on_config_save(sender, instance, **kwargs):
    """
    When ADOSyncSchedule is saved, reschedule the background job
    """
    # Import here to avoid circular imports
    from core.models import ADOSyncSchedule
    
    if sender == ADOSyncSchedule:
        try:
            from core.scheduler import reschedule_from_ado_config
            reschedule_from_ado_config()
            import logging
            logger = logging.getLogger(__name__)
            logger.info("[Signal] ADO sync schedule updated, rescheduling job...")
        except Exception as e:
            import logging
            logger = logging.getLogger(__name__)
            logger.error(f"[Signal] Failed to reschedule ADO sync: {str(e)}")


# ============================================================================
# Scan Reports & Findings Signals
# ============================================================================
from django.db.models.signals import pre_delete
from .models import ScanReport, Finding


@receiver(pre_save, sender=ScanReport)
def set_scanreport_created_by(sender, instance, **kwargs):
    """
    Auto-populate created_by on ScanReport creation if not already set.
    Uses thread-local request context populated by HistoryRequestMiddleware
    (where available). Falls back gracefully when no request context exists.
    """
    if instance.pk is not None:
        return  # only on create
    if instance.created_by is not None:
        return  # explicitly provided
    user = _get_current_user()
    if user is not None and isinstance(user, User):
        instance.created_by = user


@receiver(pre_save, sender=Finding)
def set_finding_created_by(sender, instance, **kwargs):
    """
    Auto-populate created_by on Finding creation if not already set.
    """
    if instance.pk is not None:
        return  # only on create
    if instance.created_by is not None:
        return  # explicitly provided
    user = _get_current_user()
    if user is not None and isinstance(user, User):
        instance.created_by = user


def _get_current_user():
    """
    Retrieve the current request user, if available.

    HistoryRequestMiddleware (django-simple-history) attaches the request and
    its user to a thread-local, so we can pick it up here to auto-populate
    audit fields like created_by without requiring views to set it explicitly.
    Returns None if no request context is available (e.g. shell/scripts).
    """
    try:
        from simple_history.models import _history_undefined
        from simple_history.middleware import HistoricalRequestMiddleware
    except Exception:
        pass

    try:
        # simple-history exposes the current request via thread-local
        from simple_history.middleware import get_history_request
        request = get_history_request()
        if request is not None and getattr(request, 'user', None) is not None:
            return request.user
    except Exception:
        pass

    try:
        from crum import get_current_user as _crum_get_user
        return _crum_get_user()
    except Exception:
        return None


# ---------------------------------------------------------------------------
# Cascade media deletion signals (Task 3 — implemented via core.utils.media_handler)
# ---------------------------------------------------------------------------
@receiver(pre_delete, sender=Finding)
def delete_finding_media_on_delete(sender, instance, **kwargs):
    """
    Cascade-delete the media folder for a Finding before the row is removed.
    Removes ``media/findings/{feature}/{report}/{finding}/`` (and its
    ``images/`` subfolder). Failures are logged but never bubble up — they
    must not block the model deletion.
    """
    try:
        from core.utils.media_handler import delete_finding_media_folder
        feature_uuid = str(instance.scan_report.feature_id)
        scan_report_uuid = str(instance.scan_report_id)
        finding_uuid = str(instance.id)
        delete_finding_media_folder(
            finding_uuid=finding_uuid,
            feature_uuid=feature_uuid,
            scan_report_uuid=scan_report_uuid,
        )
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning(
            "Finding media deletion skipped for %s: %s", instance.id, exc
        )


@receiver(pre_delete, sender=ScanReport)
def delete_scanreport_media_on_delete(sender, instance, **kwargs):
    """
    Cascade-delete the media folder for a ScanReport (and all child findings'
    media) before the row is removed. Removes
    ``media/findings/{feature}/{report}/``.
    """
    try:
        from core.utils.media_handler import delete_report_media_folder
        feature_uuid = str(instance.feature_id)
        scan_report_uuid = str(instance.id)
        delete_report_media_folder(
            scan_report_uuid=scan_report_uuid,
            feature_uuid=feature_uuid,
        )
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning(
            "ScanReport media deletion skipped for %s: %s", instance.id, exc
        )


@receiver(pre_delete, sender=Feature)
def delete_feature_media_on_delete(sender, instance, **kwargs):
    """
    Cascade-delete all scan-report/findings media for a Feature before the
    row is removed. Removes the entire ``media/findings/{feature}/`` folder.
    """
    try:
        from core.utils.media_handler import delete_feature_findings_media
        feature_uuid = str(instance.id)
        delete_feature_findings_media(feature_uuid=feature_uuid)
    except Exception as exc:
        import logging
        logging.getLogger(__name__).warning(
            "Feature media deletion skipped for %s: %s", instance.id, exc
        )

