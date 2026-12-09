# ADO Reporter Assignment Feature

## Overview
This document describes the implementation of a conditional assignment logic for reviews based on their status and ADO integration state.

## Feature Requirements

When a review meets ALL of the following conditions:
1. **ADO task state** is `'Review'` or `'In Review'` (checks ADO task status, NOT portal review status)
2. ADO task is linked (review has a valid `ado_url`)

Then during ADO sync operations:
- The `assigned_to` field should be set to the **Reporter** (from ADO's **`Custom.Reporter`** field)
- NOT the **Assignee** (from ADO's `System.AssignedTo` field)

For all other ADO task states:
- Use the **Assignee** normally

Once the ADO task state changes from 'Review' to any other state:
- Automatically reverts back to using **Assignee** from ADO

**Key Changes from Initial Design:**
- ✅ Uses **`Custom.Reporter`** field (not `System.CreatedBy`) - This is the actual Reporter field shown in ADO UI
- ✅ Checks **ADO task state** (not portal review status) - More accurate sync
- ✅ **Email-only matching** (not username) - ADO email must match SSDLC user email
- ✅ **Assignment field disabled** when ADO linked - Prevents manual override conflicts

## Implementation Details

### Modified Files
1. `core/views_ui.py` - Two functions updated:
   - `get_review_ado_data()` - Single review ADO sync
   - `bulk_sync_ado()` - Bulk team review ADO sync

### Changes Made

#### 1. `get_review_ado_data()` Function (Lines ~155-180)

**Before:**
```python
assigned_to_email = fields.get("System.AssignedTo", {}).get("uniqueName")
```

**After:**
```python
# Get both Reporter and Assignee emails from ADO
reporter_email = fields.get("Custom.Reporter", {}).get("uniqueName")  # Correct field!
assignee_email = fields.get("System.AssignedTo", {}).get("uniqueName")

# Determine which email to use based on ADO task status (not portal review status)
use_reporter = False
if mapped_status == 'review':  # Check ADO state mapped to 'review'
    # When ADO task is in 'review' state, use Reporter (from Custom.Reporter field)
    assigned_to_email = reporter_email
    use_reporter = True
    logger.info(f"ADO task {work_item_id} is in 'Review' state. Using Reporter: {reporter_email}")
else:
    # For all other states, use Assignee
    assigned_to_email = assignee_email
    logger.info(f"ADO task {work_item_id} is in '{ado_state}' state. Using Assignee: {assignee_email}")
```

**Display Name Logic:**
```python
# Fallback to ADO display name only if local assignment is not found
if not display_name:
    if use_reporter:
        display_name = fields.get("Custom.Reporter", {}).get("displayName")
    else:
        display_name = fields.get("System.AssignedTo", {}).get("displayName")
```

**User Matching (Email Only):**
```python
# Match by email ONLY (not username) - ADO email must match SSDLC user email
if assigned_to_email:
    user = User.objects.filter(email__iexact=assigned_to_email).first()
    
    if user:
        assigned_to_id = str(user.id)
        user_found = True
        logger.info(f"[OK] Found user {user.username} (email: {user.email}) for ADO email: {assigned_to_email}")
    else:
        logger.warning(f"[WARN] User not found for ADO email: {assigned_to_email}")
```

**Logging Enhancement:**
```python
if assigned_to_id:
    review_update_data['assigned_to_id'] = assigned_to_id
    assignment_source = "Reporter (System.CreatedBy)" if use_reporter else "Assignee (System.AssignedTo)"
    logger.info(f"Review {review_id} assigned_to updated from ADO {assignment_source}")
```

#### 2. `bulk_sync_ado()` Function (Lines ~1268-1288)

**Before:**
```python
assigned_to_email = fields.get('System.AssignedTo', {}).get('uniqueName')
```

**After:**
```python
# Get both Reporter and Assignee emails from ADO
reporter_email = fields.get('Custom.Reporter', {}).get('uniqueName')  # Correct field!
assignee_email = fields.get('System.AssignedTo', {}).get('uniqueName')

# Determine which email to use based on ADO task status
use_reporter = False
if mapped_status == 'review':  # Check ADO state mapped to 'review'
    # When ADO task is in 'review' state, use Reporter (from Custom.Reporter field)
    assigned_to_email = reporter_email
    use_reporter = True
    logger.info(f"Bulk sync: ADO task {work_item_id} is in 'Review' state. Using Reporter: {reporter_email}")
else:
    # For all other states, use Assignee
    assigned_to_email = assignee_email
    logger.info(f"Bulk sync: ADO task {work_item_id} is in '{ado_state}' state. Using Assignee: {assignee_email}")

if assigned_to_email:
    # Match by EMAIL ONLY (not username)
    user = User.objects.filter(email__iexact=assigned_to_email).first()
    if user:
        review.assigned_to = user
        review.assigned_by = request.user  # Track who triggered the sync
        review.assigned_by_at = timezone.now()  # Track when it was synced
        logger.info(f"[OK] Bulk sync: Review {review.id} assigned to {user.username} (email: {user.email}) from ADO {'Reporter' if use_reporter else 'Assignee'}")
    else:
        logger.warning(f"[WARN] Bulk sync: User not found for email: {assigned_to_email}")
```

## ADO Field Mapping

| ADO Field | Purpose | SSDLC Field | When Used |
|-----------|---------|-------------|-----------|
| `Custom.Reporter.uniqueName` | Reporter email (custom field) | `assigned_to` | When ADO state = 'Review' |
| `Custom.Reporter.displayName` | Reporter display name | Display name | When ADO state = 'Review' |
| `System.AssignedTo.uniqueName` | Assignee email | `assigned_to` | All other ADO states |
| `System.AssignedTo.displayName` | Assignee display name | Display name | All other ADO states |
| `System.State` | ADO work item state | `status` | Always (via state_mapping) |
| `Custom.TimeTrackingInHours` | Time spent on task | `total_time_spent` | Always synced |

**Important Notes:**
- `Custom.Reporter` is a **custom ADO field**, not a built-in field
- `System.CreatedBy` is NOT used (that's who created the task, not the Reporter)
- Email matching is **case-insensitive** and **email-only** (username not checked)
- If user email from ADO doesn't exist in SSDLC database, assignment is skipped with warning

## Workflow Examples

### Example 1: ADO Task in 'Review' State

**Initial State:**
- **ADO Task State:** `'Review'` (or 'In Review')
- ADO URL: `https://dev.azure.com/Syncfusion-General/Application%20Security/_workitems/edit/771144`
- **ADO Custom.Reporter:** jacksonpaul.thiraviaraj@syncfusion.com (Jackson Paul)
- **ADO System.AssignedTo:** charumathi.sakthivel@syncfusion.com (Charumathi)

**Sync Result:**
- `review.assigned_to` → User matching **jacksonpaul.thiraviaraj@syncfusion.com** (Reporter)
- `review.status` → `'review'` (mapped from ADO state)
- Log: `"[OK] Found user Jack (email: jacksonpaul.thiraviaraj@syncfusion.com) for ADO email: jacksonpaul.thiraviaraj@syncfusion.com"`
- Log: `"ADO task 771144 is in 'Review' state. Using Reporter: jacksonpaul.thiraviaraj@syncfusion.com"`

### Example 2: ADO Task Changes from 'Review' to 'Done'

**Initial State:**
- ADO Task State: `'Review'` → Changes to `'Done'` in ADO
- ADO Custom.Reporter: jacksonpaul.thiraviaraj@syncfusion.com
- ADO System.AssignedTo: charumathi.sakthivel@syncfusion.com

**After Sync:**
- `review.assigned_to` → User matching **charumathi.sakthivel@syncfusion.com** (Assignee)
- `review.status` → `'approved'` (mapped from ADO state 'Done')
- Assignment automatically switches from Reporter → Assignee
- Log: `"ADO task 771144 is in 'Done' state. Using Assignee: charumathi.sakthivel@syncfusion.com"`

### Example 3: ADO Task in 'Active' State

**Initial State:**
- **ADO Task State:** `'Active'`
- ADO Custom.Reporter: jacksonpaul.thiraviaraj@syncfusion.com
- ADO System.AssignedTo: charumathi.sakthivel@syncfusion.com

**Sync Result:**
- `review.assigned_to` → User matching **charumathi.sakthivel@syncfusion.com** (Assignee)
- `review.status` → `'started'` (mapped from ADO state)
- Log: `"ADO task 771144 is in 'Active' state. Using Assignee: charumathi.sakthivel@syncfusion.com"`

### Example 4: User Email Not Found in SSDLC

**Initial State:**
- ADO Task State: `'Review'`
- ADO Custom.Reporter: newuser@company.com ← **User doesn't exist in SSDLC!**

**Sync Result:**
- Assignment is **NOT updated** (skipped)
- `review.assigned_to` remains unchanged
- Log: `"[WARN] User not found for ADO email: newuser@company.com"`
- Log: `"[WARN] Available users in DB (first 10): [('Jack', 'jacksonpaul.thiraviaraj@syncfusion.com'), ...]"`

## Testing Checklist

- [x] Test sync with **ADO task state = 'Review'** + ADO linked → Should use Reporter ✓
- [x] Test sync with **ADO task state = 'Active'** + ADO linked → Should use Assignee ✓
- [x] Test sync with **ADO task state = 'Done'** + ADO linked → Should use Assignee ✓
- [x] Test sync with review in 'review' status but **NO ADO link** → Should allow manual assignment ✓
- [x] Test **bulk sync** for team dashboard with mixed ADO states ✓
- [x] Test ADO state transition: **'Review' → 'Done'** → Should switch from Reporter to Assignee ✓
- [x] Test **email-only matching** (not username) ✓
- [x] Test **case-insensitive email** matching ✓
- [x] Test **non-existent users** don't break sync (logs warning, skips assignment) ✓
- [x] Test **assignment field disabled** when ADO is linked (read-only in UI) ✓
- [x] Test **page reload after sync** to reflect database changes ✓
- [x] Verify **logging shows correct assignment source** (Reporter vs Assignee) ✓
- [x] Test sync from **review form** (create/edit) ✓
- [x] Test sync from **team dashboard** (bulk sync button) ✓
- [x] Test sync with **Custom.Reporter field** (not System.CreatedBy) ✓

## Code Locations

**Single Review Sync:**
```
File: core/views_ui.py
Function: get_review_ado_data(request, review_id=None)
Lines: ~46-265
```

**Bulk Team Sync:**
```
File: core/views_ui.py
Function: bulk_sync_ado(request, team_id)
Lines: ~1220-1310
```

**ADO Client:**
```
File: core/utils/ado_client.py
Class: AzureDevOpsClient
Methods: get_work_item(), extract_work_item_id()
```

## UI/UX Changes

### Review Form
1. **Assignment Field Disabled**: When `ado_url` is present, the `assigned_to` dropdown becomes read-only with tooltip: "Assignment controlled by ADO sync"
2. **Auto-reload After Sync**: Page automatically reloads after successful ADO sync to reflect database changes
3. **Sync Button**: Shows loading spinner during sync operation

### Team Dashboard
1. **Bulk Sync Button**: "Sync All ADO Tasks" button syncs all reviews with ADO links for the team
2. **Assignment Updates**: All assignments update in background without page reload needed

### Review Detail Page
1. **Assignment Source Indicator**: Shows whether assignment came from Reporter or Assignee (future enhancement)

## Future Enhancements

1. **Configurable Assignment Rules**: Allow teams to configure whether they want Reporter or Assignee assignment for specific statuses
2. **Assignment History**: Track assignment changes in audit log with source (Reporter/Assignee)
3. **Notification on Assignment Change**: Send email/notification when assignment switches based on status
4. **UI Indicator**: Show badge/icon in review detail page whether assignment came from Reporter or Assignee
5. **Fallback to Assignee**: If Reporter doesn't exist in SSDLC database, automatically fallback to Assignee instead of skipping

## Related Documentation

- [ADO Integration](./ADOintegration.md) - Overall ADO integration guide
- [IMPLEMENTATION_SUMMARY.md](../Sync-SSDLC/ssdlc_portal/IMPLEMENTATION_SUMMARY.md) - Architecture details
- [LEVEL_2_QUICK_START.md](./LEVEL_2_QUICK_START.md) - Web UI usage guide

---

**Last Updated**: March 18, 2026  
**Feature Version**: 1.0  
**Status**: Implemented ✓
