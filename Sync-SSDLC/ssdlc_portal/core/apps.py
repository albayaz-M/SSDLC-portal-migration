"""
Core app initialization and configuration
"""

from django.apps import AppConfig


class CoreConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'core'
    verbose_name = 'SSDLC Portal Core'

    def ready(self):
        """Initialize signals and other startup code"""
        import core.signals  # noqa
        # Microsoft Teams Adaptive Card notifier (Release/Feature events).
        # Imported for side effects only — the module connects its
        # ``post_save`` receivers to the ``Release`` and ``Feature`` models
        # on import. See core/services/teams_webhook.py for the
        # configuration surface and supported event types.
        import core.signals_teams  # noqa
        import core.monkey_patch_user  # noqa - Apply User model customization

        # Start the APScheduler background job for ADO bulk-sync.
        # Django's auto-reloader spawns a child process with RUN_MAIN='true'.
        # The outer watcher process does NOT set RUN_MAIN, so we skip there
        # to avoid running the scheduler multiple times.
        # When --noreload is used, RUN_MAIN is never set and there is no child
        # process, so we start directly.
        import os
        if os.environ.get('DISABLE_SCHEDULER', '').strip().lower() in {'1', 'true', 'yes'}:
            return

        try:
            from core.scheduler import start_scheduler
            run_main = os.environ.get('RUN_MAIN')
            autoreload_active = os.environ.get('DJANGO_AUTORELOAD_ENV') is not None
            # Start only in the reloader child (run_main='true') or when autoreload is off
            should_start = (run_main == 'true') or (not autoreload_active)
            if should_start:
                start_scheduler()
        except Exception as exc:
            import logging
            logging.getLogger(__name__).warning(
                "ADO scheduler could not start (DB may not be ready yet): %s", exc
            )
