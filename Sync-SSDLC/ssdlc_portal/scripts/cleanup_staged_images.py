"""
Periodic cleanup of orphaned staged finding images.

When a user pastes/drops an image into a brand-new Finding form the
upload is written to ``media/findings/_staging/{user_id}/{scan_report_uuid}/images/``
and the URL is rewritten to the permanent path when the Finding is
finally saved. If the user abandons the form, the staged files become
orphans. This script removes staging folders older than ``max_age_days``.

Run with:
    Get-Content scripts\\cleanup_staged_images.py | .\\venv\\Scripts\\python.exe manage.py shell

Or schedule it from a cron / task scheduler with:
    .\\venv\\Scripts\\python.exe manage.py shell -c \
        "from core.utils.media_handler import cleanup_old_staging; print(cleanup_old_staging(7))"
"""

from core.utils.media_handler import cleanup_old_staging

DEFAULT_MAX_AGE_DAYS = 7

print("=" * 60)
print("Staged finding image cleanup")
print("=" * 60)

removed = cleanup_old_staging(DEFAULT_MAX_AGE_DAYS)
print(f"Removed {removed} staging folder(s) older than {DEFAULT_MAX_AGE_DAYS} day(s).")
