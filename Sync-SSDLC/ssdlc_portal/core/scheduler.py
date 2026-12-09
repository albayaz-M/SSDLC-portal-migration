"""
APScheduler integration for automatic ADO bulk-sync and BoldDesk sync.

The scheduler is started once when Django is fully ready (via CoreConfig.ready()).
It reads the ADOSyncSchedule and BoldDeskSyncSchedule singletons to decide intervals,
and dynamically reschedules jobs whenever admin configurations change.
"""

import logging
import os
import atexit
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from django.utils import timezone
from django.conf import settings

logger = logging.getLogger(__name__)

# Module-level singleton – shared across the process
_scheduler: BackgroundScheduler | None = None
JOB_ID_ADO = "ado_bulk_sync"
JOB_ID_BOLDDESK = "bolddesk_sync"


# ---------------------------------------------------------------------------
# Job function (called by APScheduler in a background thread)
# ---------------------------------------------------------------------------
def _run_sync_job():
    """Execute a single scheduled ADO bulk-sync run. Use lock to prevent duplicate runs."""
    from core.models import ADOSyncSchedule
    from core.services.ado_sync import run_bulk_sync
    import os

    # Lock file for the job itself, not the timer
    lock_file = os.path.join(settings.BASE_DIR, 'ado_sync_job.lock')

    # Try to grab the lock. If it already exists, someone else is running the sync.
    if os.path.exists(lock_file):
        try:
            # On Windows, if another worker has it open, this will fail.
            # If the process crashed, this will succeed and we can start fresh.
            os.remove(lock_file)
        except (IOError, OSError):
            logger.info("[Scheduler] ADO sync job already running in another process. Skipping (PID: %s)", os.getpid())
            return

    # Grab the lock
    lock_handle = None
    try:
        lock_handle = open(lock_file, 'w')
        lock_handle.write(str(os.getpid()))
        lock_handle.flush()
        
        config = ADOSyncSchedule.objects.first()
        if not config or not config.is_enabled:
            logger.info("[Scheduler] ADO sync job skipped — scheduler is disabled.")
            return

        logger.info("[Scheduler] Starting scheduled ADO bulk-sync (PID: %s)...", os.getpid())
        log = run_bulk_sync(triggered_by='scheduler', sync_all=config.sync_all)
        logger.info(
            "[Scheduler] Finished: %s synced, %s errors — status: %s (PID: %s)",
            log.reviews_synced, log.errors, log.status, os.getpid()
        )
    except Exception as exc:
        logger.error("[Scheduler] Error during ADO sync job (PID %s): %s", os.getpid(), exc)
    finally:
        # RELEASE THE LOCK so the next interval can run 3 hours later
        try:
            if lock_handle:
                lock_handle.close()
            if os.path.exists(lock_file):
                os.remove(lock_file)
            logger.info("[Scheduler] Job lock released (PID: %s).", os.getpid())
        except Exception as e:
            logger.warning("[Scheduler] Failed to release lock file: %s", e)


# ---------------------------------------------------------------------------
# BoldDesk Sync Job (called by APScheduler in a background thread)
# ---------------------------------------------------------------------------
def _run_bolddesk_sync_job():
    """Execute a single scheduled BoldDesk sync run. Use lock to prevent duplicate runs."""
    from core.models_bolddesk import BoldDeskSyncSchedule
    from core.services.bolddesk_sync import execute_bolddesk_sync

    # Lock file for the BoldDesk job
    lock_file = os.path.join(settings.BASE_DIR, 'bolddesk_sync_job.lock')

    # Try to grab the lock. If it already exists, someone else is running the sync.
    if os.path.exists(lock_file):
        try:
            os.remove(lock_file)
        except (IOError, OSError):
            logger.info("[Scheduler] BoldDesk sync job already running in another process. Skipping (PID: %s)", os.getpid())
            return

    # Grab the lock
    lock_handle = None
    try:
        lock_handle = open(lock_file, 'w')
        lock_handle.write(str(os.getpid()))
        lock_handle.flush()
        
        config = BoldDeskSyncSchedule.objects.first()
        if not config or not config.is_enabled:
            logger.info("[Scheduler] BoldDesk sync job skipped — scheduler is disabled.")
            return

        logger.info("[Scheduler] Starting scheduled BoldDesk sync (PID: %s)...", os.getpid())
        log = execute_bolddesk_sync(triggered_by='scheduler')
        logger.info(
            "[Scheduler] Finished BoldDesk sync: %s processed, %s created, %s errors — status: %s (PID: %s)",
            log.tickets_processed, log.features_created, log.errors, log.status, os.getpid()
        )
    except Exception as exc:
        logger.error("[Scheduler] Error during BoldDesk sync job (PID %s): %s", os.getpid(), exc)
    finally:
        # RELEASE THE LOCK so the next interval can run
        try:
            if lock_handle:
                lock_handle.close()
            if os.path.exists(lock_file):
                os.remove(lock_file)
            logger.info("[Scheduler] BoldDesk job lock released (PID: %s).", os.getpid())
        except Exception as e:
            logger.warning("[Scheduler] Failed to release BoldDesk lock file: %s", e)


# ---------------------------------------------------------------------------
# Public API used by apps.py and admin.py
# ---------------------------------------------------------------------------
def get_scheduler() -> BackgroundScheduler:
    global _scheduler
    if _scheduler is None:
        _scheduler = BackgroundScheduler(timezone=str(timezone.get_current_timezone()))
    return _scheduler


def start_scheduler():
    """
    Start the scheduler and register jobs based on current DB config.
    Each worker starts its own internal timer, but the job itself will lock.
    Initializes both ADO and BoldDesk sync jobs.
    """
    from core.models import ADOSyncSchedule
    from core.models_bolddesk import BoldDeskSyncSchedule

    scheduler = get_scheduler()
    if scheduler.running:
        return  # already running

    # Initialize ADO sync job
    ado_config = ADOSyncSchedule.get_or_create_default()
    if ado_config.is_enabled:
        _reschedule_ado(scheduler, ado_config)

    # Initialize BoldDesk sync job
    bolddesk_config = BoldDeskSyncSchedule.get_or_create_default()
    if bolddesk_config.is_enabled:
        _reschedule_bolddesk(scheduler, bolddesk_config)

    try:
        scheduler.start()
        logger.info("[Scheduler] APScheduler started in process %s.", os.getpid())
    except Exception as exc:
        logger.error("[Scheduler] Failed to start APScheduler: %s", exc)


def reschedule_from_ado_config():
    """
    Called from admin after saving ADOSyncSchedule so the live scheduler
    picks up the new interval / enabled state immediately.
    """
    from core.models import ADOSyncSchedule

    scheduler = get_scheduler()
    config = ADOSyncSchedule.objects.first()
    if not config:
        return

    if not config.is_enabled:
        # Remove the job if it exists
        if scheduler.get_job(JOB_ID_ADO):
            scheduler.remove_job(JOB_ID_ADO)
            logger.info("[Scheduler] ADO job removed — scheduler disabled.")
        return

    if not scheduler.running:
        try:
            scheduler.start()
        except Exception as exc:
            logger.error("[Scheduler] Failed to start scheduler on ADO reschedule: %s", exc)
            return

    _reschedule_ado(scheduler, config)


def reschedule_from_bolddesk_config():
    """
    Called from admin after saving BoldDeskSyncSchedule so the live scheduler
    picks up the new interval / enabled state immediately.
    """
    from core.models_bolddesk import BoldDeskSyncSchedule

    scheduler = get_scheduler()
    config = BoldDeskSyncSchedule.objects.first()
    if not config:
        return

    if not config.is_enabled:
        # Remove the job if it exists
        if scheduler.get_job(JOB_ID_BOLDDESK):
            scheduler.remove_job(JOB_ID_BOLDDESK)
            logger.info("[Scheduler] BoldDesk job removed — scheduler disabled.")
        return

    if not scheduler.running:
        try:
            scheduler.start()
        except Exception as exc:
            logger.error("[Scheduler] Failed to start scheduler on BoldDesk reschedule: %s", exc)
            return

    _reschedule_bolddesk(scheduler, config)


def _reschedule_ado(scheduler: BackgroundScheduler, config):
    """Add or replace the ADO sync job with the given config's interval."""
    multipliers = {'minutes': 1, 'hours': 60, 'days': 1440}  # minutes base
    minutes_value = config.interval_value * multipliers.get(config.interval_unit, 60)

    trigger = IntervalTrigger(minutes=minutes_value)

    if scheduler.get_job(JOB_ID_ADO):
        scheduler.reschedule_job(JOB_ID_ADO, trigger=trigger)
        logger.info(
            "[Scheduler] ADO job rescheduled: every %d %s",
            config.interval_value, config.interval_unit,
        )
    else:
        scheduler.add_job(
            _run_sync_job,
            trigger=trigger,
            id=JOB_ID_ADO,
            replace_existing=True,
            misfire_grace_time=300,  # 5-minute grace period
        )
        logger.info(
            "[Scheduler] ADO job added: every %d %s",
            config.interval_value, config.interval_unit,
        )


def _reschedule_bolddesk(scheduler: BackgroundScheduler, config):
    """Add or replace the BoldDesk sync job with the given config's interval."""
    multipliers = {'minutes': 1, 'hours': 60, 'days': 1440}  # minutes base
    minutes_value = config.interval_value * multipliers.get(config.interval_unit, 60)

    trigger = IntervalTrigger(minutes=minutes_value)

    if scheduler.get_job(JOB_ID_BOLDDESK):
        scheduler.reschedule_job(JOB_ID_BOLDDESK, trigger=trigger)
        logger.info(
            "[Scheduler] BoldDesk job rescheduled: every %d %s",
            config.interval_value, config.interval_unit,
        )
    else:
        scheduler.add_job(
            _run_bolddesk_sync_job,
            trigger=trigger,
            id=JOB_ID_BOLDDESK,
            replace_existing=True,
            misfire_grace_time=300,  # 5-minute grace period
        )
        logger.info(
            "[Scheduler] BoldDesk job added: every %d %s",
            config.interval_value, config.interval_unit,
        )

# Backward compatibility alias
def reschedule_from_config():
    """Backward compatibility. Reschedules ADO sync."""
    return reschedule_from_ado_config()