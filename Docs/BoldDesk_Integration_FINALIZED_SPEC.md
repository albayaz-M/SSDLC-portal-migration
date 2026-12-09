# BoldDesk to SSDLC Portal Integration - FINALIZED SPECIFICATION

**Date**: June 5, 2026  
**Status**: READY FOR IMPLEMENTATION  
**Session Summary**: All requirements verified and finalized with stakeholder

---

## Executive Summary

This document captures the **complete and finalized specification** for integrating BoldDesk ticketing system with the SSDLC Portal. The integration polls BoldDesk for NOC (Network Operations Center) tickets with "Open" status and automatically creates corresponding SSDLC Features with full bidirectional status synchronization.

---

## 1. Integration Overview

### Core Workflow
1. **Scheduler polls BoldDesk** for tickets matching: `ticketTypeName=NOC&status=Open`
2. **For each ticket**, check if Feature already exists (deduplication via ticket ID in Feature name)
3. **Create SSDLC Feature** with all fields mapped from BoldDesk ticket
4. **Update BoldDesk ticket** with "Feature created" comment and set status to "in-queue"
5. **Bidirectional sync**: When Feature status changes to "in-progress", update BoldDesk ticket to "in-progress"

### Execution Modes
- **Automatic**: Runs every 2 hours (configurable via Django Admin)
- **Manual**: "Run Now" button in Django Admin for immediate execution

---

## 2. Field Mapping (COMPLETE)

| SSDLC Feature Field | BoldDesk Ticket Field | Transformation Logic | Default/Fallback |
|-----|-----|-----|-----|
| **`name`** | `subject` | `{ticket_id} - {subject}` | Required |
| **`description`** | `description` | Direct copy | Empty if not provided |
| **`project`** | `Product/Platform` | Alias lookup + fallback | Fail if not found after alias resolution |
| **`feature_type`** | `Feature Type` | Alias lookup | Required via alias config |
| **`severity`** | `Priority` | Alias lookup (P1→Critical, P2→High, etc.) | Medium fallback |
| **`complexity`** | `Feature Type` | Conditional: "Minor Changes"→micro, "Feature"→medium | medium fallback |
| **`is_noc_feature`** | Fixed | Always True | ✓ Fixed |
| **`status`** | Fixed | Always "draft" | ✓ Fixed |
| **`release`** | `Release Version` | Create Release if not exists, link Feature | Auto-create Release |
| **`planned_start_date`** | N/A | NULL/Empty | ✓ Empty |
| **`planned_release_date`** | `Planned Release Date` | Direct copy (DateTime) | Nullable |
| **`NocDoc_url`** | N/A | NULL/Empty | ✓ Empty |
| **`urls`** | N/A | `[{"name": "Noc Ticket", "url": "{bolddesk_link}"}]` | ✓ Fixed format |

### Deduplication Rule
✓ **Feature name begins with BoldDesk ticket ID**  
Before creating a new Feature, check: `Feature.objects.filter(name__startswith=f"{ticket_id} -")`  
If exists, skip this ticket (log as duplicate).

---

## 3. Complexity Assignment Logic (CONDITIONAL)

**Set once during Feature creation, NOT updated later.**

```
if BoldDesk_Ticket['Feature Type'] == "Minor Changes":
    Feature.complexity = "micro"
elif BoldDesk_Ticket['Feature Type'] == "Feature":
    Feature.complexity = "medium"
else:
    Feature.complexity = "medium"  # Default fallback
```

---

## 4. Alias Mapping Configuration

### Purpose
Handle variations in BoldDesk field values (e.g., "Platform-A" in BoldDesk → "Platform A" Project in SSDLC).

### Three Alias Types

#### 1. Project Alias
Maps BoldDesk `Product/Platform` → SSDLC `Project.name`

**Example**:
- BoldDesk: `"Platform-A"` → SSDLC Project: `"Platform A"`
- BoldDesk: `"PAM"` → SSDLC Project: `"Platform A"` (multi-alias)

**Storage**: `BoldDeskAlias` model with `alias_type='project'`

#### 2. Feature Type Alias
Maps BoldDesk `Feature Type` → SSDLC `Feature.feature_type`

**Example**:
- BoldDesk: `"New Feature"` → SSDLC: `"Feature"`
- BoldDesk: `"Enhancement"` → SSDLC: `"Feature_improvement"`

**Storage**: `BoldDeskAlias` model with `alias_type='feature_type'`

#### 3. Severity/Priority Alias
Maps BoldDesk `Priority` → SSDLC `Feature.severity`

**Example**:
- BoldDesk: `"P1"` → SSDLC: `"Critical"`
- BoldDesk: `"P2"` → SSDLC: `"High"`
- BoldDesk: `"P3"` → SSDLC: `"Medium"`
- BoldDesk: `"P4"` → SSDLC: `"Low"`

**Storage**: `BoldDeskAlias` model with `alias_type='severity'`

### Alias Resolution Algorithm
```
1. Look up BoldDesk value in BoldDeskAlias table
2. If match found, use mapped SSDLC value
3. If no match:
   - For Project: Attempt direct lookup in Project table by name, fallback to creating new project
   - For Feature Type: Use default (if required field, fail with error)
   - For Severity: Use "Medium" as default
```

### Management
- Aliases are managed via Django Admin: `BoldDeskAlias` model
- Allows adding/updating/deleting aliases without code changes
- Admin can preview aliases per field type

---

## 5. BoldDesk Ticket Update After Processing

### Successful Feature Creation

1. **Add Comment to Ticket**:
   - Message: `"Feature created in SSDLC Portal: https://portal.example.com/features/{feature_uuid}/"`
   - Purpose: Audit trail and reference

2. **Update Ticket Status**:
   - New status: `"in-queue"`
   - Purpose: Prevent reprocessing on next scheduler run

### Release Synchronization (Feature → Ticket)

When SSDLC Feature's `status` field changes to `"in-progress"`:

1. **Automatic trigger**: Django signal listener on Feature model
2. **Update BoldDesk ticket**: Set status to `"in-progress"`
3. **Add Comment**: `"SSDLC Feature status updated to In Progress"`
4. **Store mapping**: Track Feature UUID → BoldDesk Ticket ID in database for reference

---

## 6. Error Handling & Logging

### Feature Creation Failure
- **Do NOT mark ticket as processed** (status remains "Open")
- **Log error details** in `BoldDeskSyncLog` with error message
- **Ticket will be retried** on next scheduler run
- **Admin notified** via Django Admin sync log view

### Common Failure Scenarios
| Scenario | Action | Log Level |
|----------|--------|-----------|
| Project not found (after alias resolution) | Skip ticket, continue | ERROR |
| Feature name already exists (dedup check) | Skip ticket, continue | INFO |
| Release Version parsing error | Use NULL, continue | WARNING |
| API connection failure | Mark sync as "failed" | ERROR |
| BoldDesk API key invalid | Mark sync as "failed" | ERROR |

---

## 7. Configuration (Environment & Admin)

### Environment Variables (.env)
```ini
# BoldDesk API Configuration
BOLDDESK_API_KEY=your-api-key-here
BOLDDESK_API_ENDPOINT=https://vapt.bolddesk.com/api/v1
BOLDDESK_DOMAIN=https://vapt.bolddesk.com/agent

# Scheduler Default (can be overridden in Admin)
BOLDDESK_SYNC_INTERVAL_VALUE=2
BOLDDESK_SYNC_INTERVAL_UNIT=hours
```

### Django Admin Configuration
- **Location**: `Core > BoldDesk Sync Schedules`
- **Singleton Record**: Only one configuration row allowed
- **Configurable Fields**:
  - `is_enabled` (Boolean toggle)
  - `interval_value` (1-999)
  - `interval_unit` (minutes, hours, days)
- **Read-only Fields**:
  - `last_triggered_at`
  - `next_run_at`
  - `created_at`
  - `updated_at`
- **Action Button**: "Run Now" (AJAX endpoint)

### Alias Management in Admin
- **Location**: `Core > BoldDesk Aliases`
- **Fields**:
  - `alias_type` (project, feature_type, severity)
  - `bolddesk_value` (source value from ticket)
  - `ssdlc_value` (target value in SSDLC)
  - `description` (optional notes)
- **CRUD operations**: Full admin interface

---

## 8. Scheduler Models

### BoldDeskSyncSchedule (Singleton)
```python
- id (UUID PK)
- is_enabled (Boolean)
- interval_value (PositiveInteger) # 1-999
- interval_unit (CharField) # 'minutes', 'hours', 'days'
- last_triggered_at (DateTime, nullable)
- next_run_at (DateTime, nullable)
- created_at (DateTime)
- updated_at (DateTime)
```

### BoldDeskSyncLog (Auto-pruned to 30 latest)
```python
- id (UUID PK)
- triggered_by (CharField) # 'scheduler' or username
- started_at (DateTime)
- finished_at (DateTime, nullable)
- status (CharField) # 'running', 'success', 'failed'
- tickets_processed (Integer)
- features_created (Integer)
- errors (Integer)
- message (TextField) # Error details or summary
```

### BoldDeskAlias (NEW - For alias management)
```python
- id (UUID PK)
- alias_type (CharField) # 'project', 'feature_type', 'severity'
- bolddesk_value (CharField) # Source value
- ssdlc_value (CharField) # Target value
- description (TextField, optional)
- created_at (DateTime)
- updated_at (DateTime)
```

### BoldDeskFeatureMapping (NEW - Track Feature ↔ Ticket relationship)
```python
- id (UUID PK)
- feature (ForeignKey to Feature, unique)
- bolddesk_ticket_id (CharField, unique) # BoldDesk ticket ID
- bolddesk_ticket_url (URLField) # Full BoldDesk ticket URL
- created_at (DateTime)
- synced_at (DateTime, nullable) # Last bi-directional sync
```

---

## 9. Scheduler Registration (APScheduler)

### Job Registration in `core/scheduler.py`

```python
# Job ID: 'bolddesk_sync'
# Handler: services.bolddesk_sync.execute_bolddesk_sync()
# Interval: From BoldDeskSyncSchedule config
# Default: Every 2 hours (if not configured)
# Reschedule logic: Update interval dynamically when config changes in Admin
```

### Manual Execution (Run Now)

```python
# AJAX Endpoint: POST /api/bolddesk/sync/run-now/
# Handler: Execute sync job immediately
# Return: JSON with status, message, counts
# Queue: Run in background thread (non-blocking)
```

---

## 10. Implementation Phases

### Phase 1: Models & Aliases
- Create `BoldDeskAlias` model
- Create `BoldDeskFeatureMapping` model
- Update `BoldDeskSyncSchedule` and `BoldDeskSyncLog` if needed
- Create Django Admin interfaces

### Phase 2: Service Layer
- Implement BoldDesk API client class
- Implement feature creation service with all field mappings
- Implement alias resolution engine
- Implement deduplication logic
- Implement error logging

### Phase 3: Scheduler Integration
- Register sync job in APScheduler
- Implement "Run Now" AJAX endpoint
- Implement reschedule logic
- Update AppConfig for startup initialization

### Phase 4: Admin UI
- Create Django Admin for schedule config with "Run Now" button
- Create Django Admin for alias management
- Create sync log viewer in Admin
- Style with Bootstrap

### Phase 5: Bidirectional Sync
- Create Django signal handler for Feature status changes
- Implement BoldDesk ticket status update
- Store mapping in `BoldDeskFeatureMapping` table

### Phase 6: Testing
- Unit tests for alias resolution
- Unit tests for field mapping
- Integration tests for full workflow
- Manual testing with actual BoldDesk API

---

## 11. API Integration Details

### BoldDesk Endpoints Used

#### 1. List/Filter Tickets
```
GET /api/v1/tickets?ticketTypeName=NOC&status=Open
Headers: Authorization: {BOLDDESK_API_KEY}
```

#### 2. Get Single Ticket Details
```
GET /api/v1/tickets/{ticketId}
Headers: Authorization: {BOLDDESK_API_KEY}
```

#### 3. Update Ticket (Status & Comment)
```
PUT /api/v1/tickets/{ticketId}
Headers: Authorization: {BOLDDESK_API_KEY}
Body: {
  "status": "in-queue",
  "description": "Feature created in SSDLC Portal..."
}
```

### Expected BoldDesk Ticket Fields
- `id` (Ticket ID)
- `subject` (Ticket subject/title)
- `description` (Ticket description)
- `Product/Platform` (Custom field or standard)
- `Feature Type` (Custom field)
- `Priority` (Standard field)
- `Release Version` (Custom field)
- `Planned Release Date` (Custom field)

---

## 12. Session Notes & Decisions

### Key Decisions Made
✓ Release version auto-creation if not exists  
✓ Complexity set once at creation (not updated)  
✓ Feature name includes ticket ID for deduplication  
✓ Alias support for flexible mapping  
✓ "Run Now" button for manual execution  
✓ Bi-directional sync for status changes  
✓ All failures logged, tickets not marked as processed  
✓ Default interval: 2 hours  

### Known Constraints
- Feature creation must happen before Release creation (or auto-create Release)
- Project must exist or be created during feature creation
- BoldDesk API response must include all required fields

---

## 13. Testing Checklist

- [ ] BoldDesk API connectivity and authentication
- [ ] Field mapping accuracy for all ticket types
- [ ] Alias resolution (all three types)
- [ ] Deduplication (same ticket not processed twice)
- [ ] Release auto-creation
- [ ] Feature creation with all fields populated
- [ ] BoldDesk ticket update (status + comment)
- [ ] Scheduler execution (automatic)
- [ ] "Run Now" button execution
- [ ] Error logging for failures
- [ ] Bi-directional sync (Feature status → Ticket status)
- [ ] Admin UI functionality
- [ ] Django Admin forms for schedule and aliases

---

## Document Versions

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2026-06-05 | Initial finalized specification with all field mappings, alias support, and execution modes confirmed |

---

**End of Specification**
