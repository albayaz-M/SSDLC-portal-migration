# BoldDesk Integration - Phase 4: Scheduler Integration (COMPLETED)

**Date**: June 5, 2026  
**Phase**: 4 (Scheduler Integration)  
**Status**: ✅ COMPLETED

---

## Overview

Phase 4 implements the background scheduler integration for BoldDesk synchronization. This includes:
- ✅ Job registration in APScheduler
- ✅ Manual "Run Now" trigger via AJAX
- ✅ Admin action button with live feedback
- ✅ Automatic reschedule on config changes via Django signals
- ✅ Database migrations for all models

---

## Implementation Details

### 1. Scheduler Integration (`core/scheduler.py`)

#### Changes:
- Renamed `JOB_ID` to `JOB_ID_ADO` for clarity
- Added `JOB_ID_BOLDDESK = "bolddesk_sync"` constant
- Added `_run_bolddesk_sync_job()` function (mirrors ADO pattern with lock file)
- Updated `start_scheduler()` to initialize both ADO and BoldDesk jobs
- Added `reschedule_from_bolddesk_config()` function
- Added `_reschedule_bolddesk()` function for job rescheduling
- Added backward compatibility: `reschedule_from_config()` delegates to `reschedule_from_ado_config()`

#### Job Execution Details:
- **Lock File**: `bolddesk_sync_job.lock` (prevents concurrent runs)
- **Log Tracking**: Creates `BoldDeskSyncLog` entry for each execution
- **Status**: Captures tickets_processed, features_created, errors
- **Automatic Re-enable**: If config becomes disabled, job is removed from scheduler

#### Code Flow:
```
APScheduler fires job at configured interval
    ↓
_run_bolddesk_sync_job() acquires lock file
    ↓
Checks if BoldDeskSyncSchedule.is_enabled
    ↓
Calls execute_bolddesk_sync(triggered_by='scheduler')
    ↓
Service layer processes tickets and creates features
    ↓
Log entry saved with results
    ↓
Lock file released
```

---

### 2. Manual "Run Now" Endpoint (`core/views.py`)

#### New View:
```python
class BoldDeskSyncRunNowView(APIView):
    permission_classes = [permissions.IsAdminUser]
    
    POST /api/bolddesk/sync/run-now/
```

#### Features:
- **Authentication**: Admin-only access (can be relaxed per requirements)
- **Non-blocking**: Executes sync in background thread (returns 202 Accepted)
- **Response Format**:
  ```json
  {
    "success": true,
    "message": "BoldDesk sync started in background. Check sync logs for progress.",
    "status": "queued"
  }
  ```
- **Error Handling**: Catches exceptions, returns 400 with error message

#### URL Registration:
```python
# core/urls.py
path('bolddesk/sync/run-now/', views.BoldDeskSyncRunNowView.as_view(), name='bolddesk-sync-run-now')
```

---

### 3. Admin Interface Integration

#### Admin Action Button
- Location: `BoldDeskSyncScheduleAdmin` change view
- Button Style: Blue (#0ea5e9) with gear icon
- Template: `admin/bolddesksyncschedule_change_form.html`

#### Admin Template Features:
- **Visual Feedback**: Real-time status display with color coding
- **API Check**: Displays warning if `BOLDDESK_API_KEY` not set in .env
- **Auto-disable**: Button disabled if API key not configured
- **Auto-refresh**: Page reloads after 3 seconds when sync queued
- **Status Colors**:
  - 🟢 Green: `success`
  - 🔵 Blue: `queued`
  - 🔴 Red: `error` / `failed`

#### Template Location:
```
templates/admin/bolddesksyncschedule_change_form.html
```

#### JavaScript Handler:
```javascript
function boldDeskRunNow() {
  // 1. Disable button and show loading state
  // 2. Send POST to /api/bolddesk/sync/run-now/
  // 3. Parse JSON response
  // 4. Display status with appropriate color
  // 5. Auto-reload page if queued
}
```

---

### 4. Signal Handlers (`core/signals.py`)

#### New Signals:
```python
@receiver(post_save, sender=BoldDeskSyncSchedule)
def reschedule_bolddesk_on_config_save(sender, instance, **kwargs)
    # Triggered when admin saves BoldDeskSyncSchedule
    # Calls: reschedule_from_bolddesk_config()
    
@receiver(post_save, sender=ADOSyncSchedule)
def reschedule_ado_on_config_save(sender, instance, **kwargs)
    # Triggered when admin saves ADOSyncSchedule
    # Calls: reschedule_from_ado_config()
```

#### Flow:
1. Admin saves config in Django Admin
2. Django signal fires `post_save`
3. Signal handler calls `reschedule_from_bolddesk_config()`
4. Scheduler updates interval immediately (no app restart needed)
5. Log entry created for audit trail

---

### 5. Database Migrations

#### Migration File:
```
core/migrations/0024_bolddesksynclog_features_created_bolddesksyncschedule_alias_mappings_and_more.py
```

#### Changes:
1. **BoldDeskSyncLog**: Added `features_created` field (int)
2. **BoldDeskSyncSchedule**: Added `alias_mappings` field (JSONField)
3. **BoldDeskFeatureMapping**: Created new model for tracking Feature ↔ Ticket relationships
4. **Field Defaults**: Updated default values for consistency
   - `interval_value`: 2 (default: every 2 hours)
   - `interval_unit`: 'hours'

#### Run Migrations:
```bash
python manage.py migrate
```

---

## Testing the Implementation

### 1. Manual Testing via Admin
1. Go to Django Admin: `http://localhost:8000/admin/`
2. Navigate to: **Core > BoldDesk Sync Schedules**
3. Click the only record to open change view
4. Verify "Manual Sync" button is visible
5. Click "▶ Run Now" button
6. Observe status message (should show "QUEUED")
7. Wait 3 seconds for page to reload
8. Check **BoldDesk Sync Logs** tab to see execution result

### 2. Verify Configuration Persistence
1. Save config changes (enable/interval) in Admin
2. Observe that job reschedules without app restart
3. Check logs for "rescheduled" message

### 3. Check API Endpoint Directly
```bash
# Using curl
curl -X POST http://localhost:8000/api/bolddesk/sync/run-now/ \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json"

# Response: 202 Accepted
{
  "success": true,
  "message": "BoldDesk sync started in background...",
  "status": "queued"
}
```

### 4. Verify Lock File Mechanism
1. Manually start sync via "Run Now"
2. Quickly click "Run Now" again (within 1 sec)
3. Second click should return 202 but sync should not run twice
4. Check `bolddesk_sync_job.lock` file in project root

---

## What Still Needs to Be Done

### Phase 5: Bi-directional Sync (NOT COMPLETED)
- [ ] Signal handler for Feature status changes → BoldDesk ticket updates
- [ ] Store Feature UUID → BoldDesk Ticket ID mapping
- [ ] Implement reverse sync logic

### Phase 6: Testing & Validation (SKIPPED PER REQUEST)
- Unit tests for BoldDesk API client
- Integration tests
- Manual testing with real BoldDesk API

---

## Configuration Requirements

### Environment Variables (in `.env`):
```ini
BOLDDESK_API_KEY=your-bolddesk-api-key
BOLDDESK_API_ENDPOINT=https://vapt.bolddesk.com/api/v1
BOLDDESK_DOMAIN=vapt.bolddesk.com
```

### Default Scheduler Settings:
- **Interval**: Every 2 hours
- **Unit**: hours
- **Enabled**: False (manual enable in Admin)

---

## Key Files Modified/Created

### Modified Files:
1. ✅ `core/scheduler.py` - Scheduler job registration
2. ✅ `core/views.py` - "Run Now" AJAX endpoint
3. ✅ `core/urls.py` - URL routing
4. ✅ `core/signals.py` - Signal handlers
5. ✅ `core/admin.py` - Admin configuration

### Created Files:
1. ✅ `templates/admin/bolddesksyncschedule_change_form.html` - Admin template
2. ✅ `core/migrations/0024_*.py` - Database migrations

### Existing Files (Already Complete):
- `core/models_bolddesk.py` - BoldDesk models
- `core/services/bolddesk_sync.py` - Sync service
- `.env.example` - Environment template (already has BOLDDESK vars)

---

## Troubleshooting

### Issue: "Run Now" button disabled
**Solution**: Set `BOLDDESK_API_KEY` in `.env` file

### Issue: Job not running at scheduled interval
**Solution**: 
1. Check that `BoldDeskSyncSchedule.is_enabled = True`
2. Check logs for scheduler errors
3. Verify that Django app is running (scheduler starts on app boot)

### Issue: Multiple sync runs happening simultaneously
**Solution**: Lock file mechanism should prevent this. Check:
1. That `bolddesk_sync_job.lock` exists in project root
2. That process hasn't crashed while holding lock

### Issue: "Run Now" returns 400 error
**Solution**:
1. Check that user is an admin (IsAdminUser permission)
2. Check server logs for exception details
3. Verify BOLDDESK_API_KEY is set in .env

---

## Next Steps (Phase 5 & 6)

### Phase 5: Bi-directional Sync
- Listen for Feature status changes to 'in-progress'
- Update BoldDesk ticket status automatically
- Track mapping in BoldDeskFeatureMapping table

### Phase 6: Testing (if needed in future)
- Create unit tests with mocked API
- Create integration tests with real API
- Manual testing with BoldDesk sandbox

---

## Summary

**Phase 4 is complete!** ✅

The BoldDesk scheduler is now fully integrated with:
- ✅ APScheduler job running at configurable intervals
- ✅ Manual "Run Now" button in Django Admin
- ✅ AJAX endpoint for triggering sync immediately
- ✅ Signal handlers for dynamic rescheduling
- ✅ Database migrations for all models
- ✅ Admin template with live feedback

All pieces are in place for automatic NOC ticket polling and SSDLC Feature creation.

---

**Ready for**: Phase 5 (Bi-directional Sync) or Production Deployment
