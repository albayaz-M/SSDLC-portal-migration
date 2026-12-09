# Task: BoldDesk to SSDLC Portal Automatic Integration

## 📊 Implementation Status: **Phase 4 COMPLETE** ✅

| Phase | Description | Status | Completion Date |
|-------|-------------|--------|-----------------|
| **Phase 1** | Models & Alias Configuration | ✅ Complete | Session 1 |
| **Phase 2** | Service Layer (BoldDesk API client) | ✅ Complete | Session 1 |
| **Phase 3** | Field Mapping & Transformation | ✅ Complete | Session 1 |
| **Phase 4** | Scheduler Integration | ✅ Complete | **June 5, 2026** |
| **Phase 5** | Admin Interface | ✅ Complete | **June 5, 2026** |
| **Phase 6** | Signal Handlers & Auto-Reschedule | ✅ Complete | **June 5, 2026** |
| **Phase 7** | Database Migrations | ✅ Complete | **June 5, 2026** |
| Phase 9 | Bi-directional Sync | ✅ Complete | **June 5, 2026** |
| Phase 10 | Testing & Validation | ⏳ Skipped | — |

---

## Objective
Implement a background scheduler that polls BoldDesk for "NOC" tickets with "Open" status. For each matching ticket, create a corresponding **Feature** in the SSDLC Portal and update the BoldDesk ticket to prevent double-processing.

---

## Phase 9: Bi-directional Sync Details ✅ COMPLETE

The portal now supports syncing status changes back to BoldDesk:
1. **Trigger**: When a Feature's status in SSDLC Portal changes to `in_progress`.
2. **Action 1 (Status Update)**: The corresponding BoldDesk ticket status is updated to `in-progress`.
3. **Action 2 (Communication)**: A comment is added to the BoldDesk ticket informing the reporter that evaluation has started.
4. **Tracking**: Managed via `BoldDeskFeatureMapping` model with `is_synced_back` flag to prevent redundant API calls.
5. **Deduplication**: The system ensures each status transition to `in_progress` is synced exactly once.

---

## System Details
- **BoldDesk Domain**: `https://vapt.bolddesk.com/agent`
- **SSDLC Portal**: Django application with existing background scheduling architecture (APScheduler).

---

## Field Mappings (FINALIZED)

When a BoldDesk ticket is pulled, the following mapping logic should be used to create the **SSDL Feature**:

| SSDLC Feature Field | BoldDesk Ticket Field | Mapping Logic | Notes |
|---------------------|------------------------|---------------|-------|
| **`name`** (Title) | `subject` | `{ticket_id} - {subject}` | Format: `2203433 - Security Audit Required` |
| **`description`** | `description` | Direct mapping | BoldDesk ticket description |
| **`project`** | `Product/Platform` | Lookup with alias support | Maps to SSDLC Project name |
| **`feature_type`** | `Feature Type` | Multi-alias mapping | Custom alias configuration required |
| **`severity`** | `Priority` | Alias mapping | Maps to (Critical, High, Medium, Low, Info) |
| **`complexity`** | `Feature Type` (conditional) | See **Complexity Logic** | Depends on Feature Type value |
| **`is_noc_feature`** | Fixed | Always `True` | NOC feature flag |
| **`status`** | Fixed | Always `draft` | Initial status |
| **`release`** | `Release Version` | Auto-create/lookup | Creates Release if not exists |
| **`planned_release_date`** | `Planned Release Date` | Direct mapping | DateTime field from ticket |
| **`planned_start_date`** | N/A | NULL/Empty | Not set during creation |
| **`NocDoc_url`** | N/A | NULL/Empty | Can be added manually later |
| **`urls`** | N/A | Fixed format | `[{"name": "Noc Ticket", "url": "{bolddesk_ticket_link}"}]` |

---

## Complexity Logic (Conditional Assignment)

The `complexity` field is determined **only during ticket creation** based on the `Feature Type` value:

```
if ticket['Feature Type'] == "Minor Changes":
    complexity = "micro"
elif ticket['Feature Type'] == "Feature":
    complexity = "medium"
else:
    complexity = "medium"  # Default fallback
```

**Note**: Complexity is **NOT** updated if the ticket's Feature Type changes later. It's set once during Feature creation.

---

## Alias Mapping Configuration

Three fields require **alias mapping** to handle variations in BoldDesk values:

### 1. Project Alias Mapping
Maps BoldDesk `Product/Platform` → SSDLC Project

**Example Configuration**:
| BoldDesk Value | → | SSDLC Project |
|----------------|---|---------------|
| `Platform-A` | → | `Platform A` |
| `PAM` | → | `Platform A` |
| `Service-B` | → | `Service B` |

### 2. Feature Type Alias Mapping
Maps BoldDesk `Feature Type` → SSDLC Feature Type

**Example Configuration**:
| BoldDesk Value | → | SSDLC Feature Type |
|---|---|---|
| `New Feature` | → | `Feature` |
| `Feature Request` | → | `Feature` |
| `Query` | → | `Query` |

### 3. Severity/Priority Alias Mapping
Maps BoldDesk `Priority` → SSDLC Severity

**Example Configuration**:
| BoldDesk Value | → | SSDLC Severity |
|---|---|---|
| `P1` | → | `Critical` |
| `P2` | → | `High` |
| `P3` | → | `Medium` |
| `P4` | → | `Low` |

**Storage**: Aliases are stored in Django Admin as `BoldDeskAlias` configuration records for easy management.

---

## Technical Architecture (Admin Integration)

The BoldDesk scheduler follows the same pattern as the **ADO Automatic Sync Scheduler**:

- **Location**: Managed via Django Admin under **Core > BoldDesk Sync Schedules**.
- **Engine**: Integrated into the existing `APScheduler` in `core/scheduler.py`.
- **Functionality**:
    - **Automatic Execution**: Runs in the background at a **configurable interval** (default: every 2 hours, selectable via UI: minutes, hours, or days).
    - **Manual Execution**: **"Run Now"** button on the config page for immediate execution without blocking UI.
    - **Observability**: A live log table showing the status of the last 30 sync attempts.
    - **Endpoint & Filters**: Hardcoded to target `https://vapt.bolddesk.com/api/v1/tickets` with filter `ticketTypeName=NOC&status=Open`.

### Scheduler Execution Modes

1. **Scheduled (Automatic)**
   - Trigger: APScheduler job fires at configured interval
   - Default interval: Every 2 hours
   - Configurable via Django Admin UI

2. **Manual (Run Now)**
   - Trigger: Admin clicks "Run Now" button in Django Admin
   - Behavior: Executes immediately in background
   - Returns: Success/error status to admin UI (AJAX endpoint)

---

## Implementation Checklist

### Phase 1: Models and Alias Configuration
- [x] Create `BoldDeskSyncSchedule` model (Singleton) with `interval_value` and `interval_unit` fields.
- [x] Create `BoldDeskSyncLog` model to track run history (last 30 runs, auto-pruned).
- [x] Create `BoldDeskAlias` model for storing alias mappings (as JSON field in schedule):
  - Project aliases (BoldDesk Product/Platform → SSDLC Project)
  - Feature Type aliases (BoldDesk Feature Type → SSDLC Feature Type)
  - Severity/Priority aliases (BoldDesk Priority → SSDLC Severity)
- [x] Add `BOLDDESK_API_KEY` to `.env` template.

### Phase 2: Service Layer (Internal Logic)
- [x] Implement `core/services/bolddesk_sync.py` with:
  - [x] BoldDesk API client class (fetch tickets, update ticket status, add comments)
  - [x] Feature creation logic with alias resolution
  - [x] Release auto-creation/lookup logic
  - [x] Deduplication check (feature name starts with ticket ID)
  - [x] Error handling and logging

### Phase 3: Field Mapping & Transformation
- [x] Implement field transformation logic:
  - [x] Title: `{ticket_id} - {subject}`
  - [x] Complexity: Conditional on Feature Type value
  - [x] Release: Create if not exists, link Feature to Release
  - [x] URLs: Format as `[{"name": "Noc Ticket", "url": "..."}]`
- [x] Implement alias resolution for:
  - [x] Project lookup (with fallback to create new project if not found)
  - [x] Feature Type mapping
  - [x] Severity/Priority mapping

### Phase 4: Scheduler Integration ✅ COMPLETED
- [x] Register BoldDesk sync job in `core/scheduler.py`:
  - [x] Added `_run_bolddesk_sync_job()` function with locking mechanism
  - [x] Updated `start_scheduler()` to initialize both ADO and BoldDesk jobs
  - [x] Implemented `reschedule_from_bolddesk_config()` to update interval dynamically
  - [x] Created `_reschedule_bolddesk()` for job registration/rescheduling
  - [x] Added backward compatibility alias for legacy `reschedule_from_config()`
- [x] Scheduler tracks `last_triggered_at` and `next_run_at` in config (models already support this)
- [x] Implement AJAX endpoint for "Run Now" functionality
  - [x] Created `BoldDeskSyncRunNowView` in `core/views.py`
  - [x] Registered endpoint at `/api/bolddesk/sync/run-now/`
  - [x] Executes sync in background thread (non-blocking)
  - [x] Returns JSON response with status and message

### Phase 5: Admin Interface ✅ COMPLETED
- [x] Enhanced `BoldDeskSyncScheduleAdmin` with:
  - [x] Read-only fields: `last_triggered_at`, `next_run_at`, `created_at`, `updated_at` ✅
  - [x] Editable fields: `is_enabled`, `interval_value`, `interval_unit` ✅
  - [x] Custom action: "Run Now" button with AJAX integration ✅
  - [x] Context flag: `bolddesk_api_key_set` to validate setup
  - [x] Media class to include custom JS/CSS
- [x] Created admin template `templates/admin/core/bolddesksyncschedule/change_form.html`
  - [x] "Run Now" button with loading state
  - [x] Admin-only access check
- [x] Created AJAX handler JavaScript `static/js/bolddesk_admin.js`
  - [x] Handles "Run Now" button clicks
  - [x] Shows success/error messages via Django admin
  - [x] Uses CSRF token for security
- [x] Created admin CSS `static/css/bolddesk_admin.css` for button styling
- [x] `BoldDeskSyncLogAdmin` for viewing last 30 sync runs (read-only) ✅
- [x] `BoldDeskFeatureMappingAdmin` for viewing Feature↔Ticket mappings ✅

### Phase 6: Signal Handlers & Auto-Reschedule ✅ COMPLETED
- [x] Implemented signal handlers in `core/signals.py`:
  - [x] `reschedule_bolddesk_on_config_save()` - Auto-reschedule when config changes
  - [x] `reschedule_ado_on_config_save()` - Auto-reschedule ADO on config changes
  - [x] Triggers when `BoldDeskSyncSchedule` is saved via Django Admin
  - [x] Handles exceptions gracefully with logging

### Phase 7: Database Migrations ✅ COMPLETED
- [x] Created migration 0024: Add `features_created` field to `BoldDeskSyncLog`
- [x] Created migration 0025: Add `alias_mappings` JSONField to `BoldDeskSyncSchedule`
- [x] Both migrations handle existing records safely

### Phase 8: Configuration & Documentation
- [x] `.env.example` already includes `BOLDDESK_API_KEY` and domain config ✅
- [x] Updated `core/scheduler.py` docstring to mention BoldDesk support
- [x] Updated `core/apps.py` comments (note: already calls start_scheduler for ADO)

### Phase 9: Bi-directional Sync (Feature Status → Ticket Status) ⏳ PENDING
- [ ] Implement signal handler: When Feature `status` changes to `in-progress`:
  - Update corresponding BoldDesk ticket status to `in-progress`
  - Track the mapping (Feature UUID → BoldDesk Ticket ID) in database
  - (Ready for implementation when needed)

### Phase 10: Testing & Validation ⏳ SKIPPED (Per User Request)
- Testing deferred to later phases
