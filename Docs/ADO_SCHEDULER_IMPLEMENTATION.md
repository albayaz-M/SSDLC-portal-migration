# ADO Automatic Sync Scheduler — Implementation Guide

**Date:** March 19, 2026  
**Feature:** Automatic ADO Bulk-Sync Scheduler with Admin Control Panel  
**Status:** ✅ Complete

---

## Overview

Previously, ADO bulk sync was only available as a manual button on the Team Dashboard page. This feature adds a **persistent background scheduler** that runs ADO bulk-sync automatically on a configurable interval, fully controlled from the Django Admin panel. The Admin also gains a **"Run Now"** button for immediate manual triggers and a **live log table** showing the last 30 sync runs.

---

## What Was Built

### 1. Shared Sync Service — `core/services/ado_sync.py` *(new)*

The original `_sync_reviews_with_ado()` function lived exclusively in `views_ui.py`. It has been **extracted into a dedicated service module** so that both the web UI and the scheduler share the same code path — no duplication.

| Function | Purpose |
|---|---|
| `_sync_reviews_with_ado(reviews, triggered_by_user)` | Low-level: syncs a given queryset of `Review` objects with ADO. Returns `(updated_count, error_count)`. |
| `run_bulk_sync(triggered_by, sync_all)` | High-level: queries all ADO-linked reviews, calls the low-level helper, creates/updates an `ADOSyncLog` record, and updates `ADOSyncSchedule.last_triggered_at` / `next_run_at`. |

**`views_ui.py` still works unchanged** — it keeps its own local `_sync_reviews_with_ado` reference for the team-scoped dashboard button (team-specific filter), while `run_bulk_sync` operates across all teams.

---

### 2. New Database Models — `core/models.py` *(extended)*

Two new models were added:

#### `ADOSyncSchedule` — Singleton config

```python
class ADOSyncSchedule(models.Model):
    is_enabled       # Enable/disable the auto-scheduler
    interval_value   # e.g. 6
    interval_unit    # 'minutes' | 'hours' | 'days'
    sync_all         # If True, includes approved/closed reviews
    last_triggered_at  # Auto-updated after every run (read-only)
    next_run_at        # Calculated next fire time (read-only)
    updated_by         # FK to User who last saved config (read-only)
    created_at / updated_at
```

- **Singleton enforced** via `save()` — raises `ValidationError` if a second row is attempted.
- `get_or_create_default()` class method ensures the record exists on first use.
- `interval_in_seconds` property for convenience.

#### `ADOSyncLog` — Immutable run history

```python
class ADOSyncLog(models.Model):
    triggered_by   # 'scheduler' or a username string
    started_at
    finished_at
    status         # 'running' | 'success' | 'partial' | 'failed' | 'skipped'
    reviews_synced
    errors
    message
```

- **Auto-pruned to 30 rows** — `save()` deletes the oldest records beyond 30.
- Ordered by `-started_at`.

---

### 3. APScheduler Integration — `core/scheduler.py` *(new)*

Uses **APScheduler 3.10.4** (`BackgroundScheduler`) — runs as a background thread inside the Django process. No Celery, no Redis, no separate process required.

| Function | Purpose |
|---|---|
| `start_scheduler()` | Called once from `apps.py` on Django startup. Reads DB config and registers the job. |
| `reschedule_from_config()` | Called by `ADOSyncScheduleAdmin.save_model()` to apply new interval immediately without restart. |
| `_reschedule(scheduler, config)` | Internal — adds or replaces the APScheduler job using `IntervalTrigger`. |
| `_run_sync_job()` | The actual job function executed by APScheduler. Checks `is_enabled` before running. |

**Double-start protection:** The scheduler start is guarded by `RUN_MAIN` environment variable so Django's auto-reloader does not start two scheduler instances.

```python
# core/apps.py — CoreConfig.ready()
import os
if os.environ.get('RUN_MAIN', 'false') != 'false' or not os.environ.get('DJANGO_SETTINGS_MODULE'):
    from core.scheduler import start_scheduler
    start_scheduler()
```

---

### 4. Django Admin Panel — `core/admin.py` *(extended)*

Two new admin classes were registered:

#### `ADOSyncScheduleAdmin`

- **Custom change-form template**: `templates/admin/ado_sync_schedule_change_form.html`
- **Singleton UI**: "Add" button hidden when a record already exists. Delete is disabled.
- **Inline log table** (`sync_log_table` read-only field): renders the last 30 `ADOSyncLog` rows as a styled HTML table directly on the config page.
- **Live reschedule on save**: `save_model()` calls `reschedule_from_config()` so the new interval takes effect immediately — no server restart needed.
- **Extra URL** `admin/core/adosyncschedule/run-now/` (POST) — the "Run Now" AJAX endpoint.

Fieldsets:

| Section | Fields |
|---|---|
| Scheduler Configuration | `is_enabled`, `interval_value`, `interval_unit`, `sync_all` |
| Status | `last_triggered_at`, `next_run_at` |
| Metadata *(collapsed)* | `id`, `updated_by`, `created_at`, `updated_at` |
| Last 30 Sync Runs | `sync_log_table` (read-only HTML) |

#### `ADOSyncLogAdmin`

- **Read-only** — no add, change, or delete permissions.
- List display: `started_at`, coloured `status_badge`, `triggered_by`, `reviews_synced`, `errors`, `duration`, `message_preview`.
- Filterable by `status` and `triggered_by`.

---

### 5. Admin Template — `templates/admin/ado_sync_schedule_change_form.html` *(new)*

Extends `admin/change_form.html`. Appends a green **"Run Now"** panel below the standard save buttons:

- Calls `POST /admin/core/adosyncschedule/run-now/` via `fetch()`.
- Shows live result inline (status badge + synced count + error count + message).
- **Auto-reloads** the page after 2 seconds so the log table refreshes with the new entry.
- CSRF token read from cookie.

---

### 6. Dependencies Added — `requirements.txt`

```
apscheduler==3.10.4
django-apscheduler==0.6.2
```

Install command (using project Python):
```bash
python -m pip install -r requirements.txt
```

---

## Data Flow Diagram

```
Admin saves ADOSyncSchedule
        │
        ▼
 ADOSyncScheduleAdmin.save_model()
        │
        ├──► DB row updated (interval, enabled flag)
        │
        └──► reschedule_from_config()
                    │
                    ▼
           APScheduler job updated/added
           (IntervalTrigger: every N minutes/hours/days)
                    │
                    ▼  (on each fire)
           _run_sync_job()
                    │
                    ▼
           run_bulk_sync(triggered_by='scheduler')   ← core/services/ado_sync.py
                    │
                    ├──► _sync_reviews_with_ado(queryset, None)
                    │         │
                    │         ▼
                    │    ADO REST API → update Review fields
                    │
                    ├──► ADOSyncLog.objects.create(...)  → pruned to 30
                    └──► ADOSyncSchedule.last_triggered_at / next_run_at updated


Admin clicks "Run Now"
        │
        ▼
POST /admin/core/adosyncschedule/run-now/
        │
        ▼
run_bulk_sync(triggered_by=request.user.username)
        │  (same path as scheduler above)
        ▼
JSON response → rendered inline → page auto-reloads
```

---

## Files Changed / Created

| File | Change |
|---|---|
| `core/services/__init__.py` | **New** — makes `services` a package |
| `core/services/ado_sync.py` | **New** — shared `_sync_reviews_with_ado` + `run_bulk_sync` |
| `core/scheduler.py` | **New** — APScheduler setup, start, reschedule API |
| `core/apps.py` | **Modified** — `CoreConfig.ready()` calls `start_scheduler()` |
| `core/models.py` | **Modified** — added `ADOSyncSchedule` and `ADOSyncLog` models |
| `core/admin.py` | **Modified** — added `ADOSyncScheduleAdmin` and `ADOSyncLogAdmin` |
| `templates/admin/ado_sync_schedule_change_form.html` | **New** — "Run Now" button + AJAX logic |
| `requirements.txt` | **Modified** — added `apscheduler==3.10.4`, `django-apscheduler==0.6.2` |

---

## Migration

The two new models require a migration:

```bash
cd Sync-SSDLC/ssdlc_portal
python manage.py makemigrations core
python manage.py migrate
```

---

## Admin Usage Guide

### First-Time Setup

1. Navigate to **Django Admin → Core → ADO Sync Schedules**
2. A default record (disabled, every 6 hours) is created automatically if none exists.
3. Set your desired interval (e.g., `6 hours`) and tick **Is enabled**.
4. Optionally tick **Sync all** to include already-approved/closed reviews.
5. Click **Save** — the scheduler starts immediately.

### Checking Status

The **Status** section on the config page shows:
- **Last triggered at** — when the last run (manual or scheduled) fired
- **Next run at** — calculated next fire time

The **Last 30 Sync Runs** table shows every run with:

| Column | Meaning |
|---|---|
| Started At | Timestamp of run start |
| Status | `SUCCESS` / `PARTIAL` / `FAILED` / `RUNNING` / `SKIPPED` (colour-coded) |
| Triggered By | `scheduler` or the admin username |
| Synced | Number of reviews successfully updated |
| Errors | Number of reviews that failed |
| Duration | Wall-clock seconds the run took |
| Message | Summary message |

### Manual Trigger

Click **▶ Run Now** on the config page at any time to trigger an immediate sync without waiting for the next scheduled interval.

### Disabling the Scheduler

Untick **Is enabled** and save. The APScheduler job is removed from the live process immediately — no restart required.

---

## Relation to Existing Bulk Sync

The **Team Dashboard "Sync ADO"** button (`bulk_sync_ado` view, `views_ui.py`) is **unchanged**. It continues to work exactly as before, operating on a single team's reviews. The scheduler's `run_bulk_sync` operates across **all teams and all projects** for reviews that have `sync_to_ado=True` and an `ado_url` set.

Both paths use the same low-level `_sync_reviews_with_ado` logic from `core/services/ado_sync.py` (the views_ui version keeps a local copy scoped to a single team queryset built in the view).

---

## Key Design Decisions

| Decision | Rationale |
|---|---|
| APScheduler (in-process, no Celery) | Zero additional infrastructure. Single-server Django deployment. |
| Singleton `ADOSyncSchedule` | Only one schedule config makes sense; enforced in `save()`. |
| `ADOSyncLog` auto-pruned to 30 | Keeps DB lean; admin shows exactly last 30 runs. |
| `reschedule_from_config()` on admin save | New interval is live instantly — no `manage.py restart` needed. |
| Service layer extraction | Prevents code duplication between web button and scheduler job. |
| `RUN_MAIN` guard in `apps.py` | Prevents APScheduler from double-starting when Django's reloader is active. |

---

*Last updated: March 19, 2026*
