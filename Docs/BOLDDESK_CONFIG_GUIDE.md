# BoldDesk Integration Configuration Guide

This document explains how to customize the BoldDesk → SSDLC Portal sync behavior, including alias mappings and ticket update content.

## 1. How to Change Alias Mappings

Alias mappings are used to translate BoldDesk field values (like `PAM` or `P1`) into SSDLC Portal values (like `Platform A` or `Critical`). These are managed through the Django Admin interface.

### Steps to Update Aliases:
1. Log in to the **Django Admin** (usually at `http://localhost:8000/admin/`).
2. Navigate to **Core > BoldDesk Sync Schedules**.
3. Select the existing schedule configuration (there is only one).
4. Locate the **Alias Mappings** JSON field.
5. Modify the JSON structure according to your needs. The structure supports three categories:

```json
{
  "project": [
    {"bolddesk_value": "PAM", "ssdlc_value": "Platform A"},
    {"bolddesk_value": "Service-B", "ssdlc_value": "Service B"}
  ],
  "feature_type": [
    {"bolddesk_value": "New Feature", "ssdlc_value": "Feature"},
    {"bolddesk_value": "Query", "ssdlc_value": "Query"}
  ],
  "severity": [
    {"bolddesk_value": "P1", "ssdlc_value": "Critical"},
    {"bolddesk_value": "P2", "ssdlc_value": "High"}
  ]
}
```

- **bolddesk_value**: The exact text coming from the BoldDesk ticket field.
- **ssdlc_value**: The exact name of the object or choice in the SSDLC Portal.

---

## 2. How to Change Ticket Update Content

When a feature is created or its status changes, the portal updates the BoldDesk ticket with comments and status changes. These are hardcoded in the service layer and signals.

### A. Initial Creation Comment & Status
To change the comment or status set when a ticket is first imported:
- **File**: `ssdlc_portal/core/services/bolddesk_sync.py`
- **Method**: `_update_bolddesk_after_creation`
- **Code**:
```python
# Change the comment text here
comment_text = f"Feature created in SSDLC Portal: {feature_url}"

# Change the target status here (default is 'in-queue')
self.client.update_ticket(ticket_id, {'status': 'in-queue'})
```

### B. Bi-directional Sync Comment (Phase 9)
To change the comment or status set when a Feature moves to `In Progress`:
- **File**: `ssdlc_portal/core/signals.py`
- **Function**: `sync_feature_status_to_bolddesk`
- **Code**:
```python
# Change the target BoldDesk status (default is 'in-progress')
success = service.update_ticket_status(mapping.bolddesk_ticket_id, "in-progress")

# Change the comment content here
comment = f"SSDLC Portal: Evaluation has started. Status updated to In Progress..."
```

---

## 3. Restarting the Sync
If you modify the **Interval** in the Admin UI, the background scheduler automatically updates. However, if you modify the **.py code**, you must restart the Django server for changes to take effect.
