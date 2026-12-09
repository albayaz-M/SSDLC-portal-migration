# Azure DevOps Task Integration Specification

## 1. Overview
This specification details the integration between the **SSDLC Portal** and **Azure DevOps (ADO)**. The goal is to automatically synchronize security reviews created in the portal with ADO work items (Tasks/Bugs/User Stories) to ensure tracking within engineering workflows.

## 2. Integration Mapping & Data Sync Logic
The SSDLC Portal supports bidirectional awareness. If a Review has an **Azure Task URL** provided, the portal will fetch and display data from ADO.

### 2.1 Field Mapping
| SSDLC Portal Field | ADO Work Item Field | Synchronization Logic |
| :--- | :--- | :--- |
| `Review.status` | `System.State` | See State Mapping (Section 2.3) |
| `Review.assigned_to`| `System.AssignedTo` | **Default:** Used for all states except "Review" |
| `Review.assigned_to`| `Custom.Reporter` | **Override:** Used when ADO task state is "In Review" or "Review" |
| `Feature.severity`  | `Microsoft.VSTS.Common.Priority` | 1=Critical, 2=High, 3=Medium, 4=Low |
| `Review.comments`   | `System.Description` | Initial sync from ADO description |
| `Review.total_time_spent` | `Custom.TimeTrackingInHours` | Synced from ADO time tracking field |

### 2.2 Functional Behavior
1. **Manual Mode:** If no Azure Task URL is provided, the existing manual entry and status management remain unchanged.
2. **Integrated Mode (ADO-Linked):** If a URL is provided (e.g., `.../_workitems/edit/771082`):
   - Extract **Task ID** from the URL.
   - Fetch work item details via GET API.
   - **Review Overview Page:** Dynamically display ADO status, assignee, and severity.
   - **Assignee Logic (Automatic):**
     - **When ADO task state = "Review" or "In Review":** Assignment uses `Custom.Reporter` field (the person who reported the issue)
     - **For all other ADO states:** Assignment uses `System.AssignedTo` field (current assignee)
     - **User matching:** Email from ADO field must match user email in SSDLC database (case-insensitive)
     - **Manual assignment disabled:** When ADO is linked, the assigned_to field becomes read-only; all assignments come from ADO sync
3. **Sync from ADO:** A "Sync from ADO" button is available on both Create and Edit Review forms.
   - **Prerequisite:** An `ado_url` must be entered.
   - **Action:** Clicking "Sync" fetches latest data from ADO and updates the review record in the database.
   - **Automatic Sync Points:**
     - Review form load/edit
     - Team dashboard bulk sync
     - Any manual "Sync ADO" button click
   - **Data Synced:**
     - `System.State` → `Review.status` (via mapping table)
     - `Custom.Reporter` or `System.AssignedTo` → `Review.assigned_to` (based on ADO state)
     - `Custom.TimeTrackingInHours` → `Review.total_time_spent`
     - `System.Description` → `Review.input_details` (initial load)
     - `System.History` / Latest Comments → `Review.comments`
   - **UI:** The button performs an AJAX request, updates the database, and reloads the page to reflect changes.

### 2.3 State & Status Mapping
To ensure consistency, the following mapping is enforced:
| SSDLC Portal Status | ADO Work Item State | Assignment Source |
| :--- | :--- | :--- |
| `Open` | `To Do` / `New` | `System.AssignedTo` |
| `Started` | `Active` / `Doing` | `System.AssignedTo` |
| `In Progress` | `Active` | `System.AssignedTo` |
| `Review` | `In Review` / `Review` | **`Custom.Reporter`** ← Special case |
| `Approved` | `Resolved` / `Done` | `System.AssignedTo` |
| `Declined` | `Removed` / `Closed` | `System.AssignedTo` |
| `Closed` | `Closed` | `System.AssignedTo` |

### 2.4 Reporter Assignment Logic (Special Case)
**Business Rule:** When an ADO task enters the "Review" state, the review should be assigned to the person who reported the issue (`Custom.Reporter`), not the person currently working on it (`System.AssignedTo`).

**Implementation Details:**
1. **Field Used:** `Custom.Reporter` (a custom ADO field containing the reporter's identity)
2. **Trigger Condition:** ADO task state is mapped to "Review" status
3. **Matching Logic:** 
   - Extract `uniqueName` (email) from `Custom.Reporter` field
   - Search SSDLC database for user with matching email (case-insensitive)
   - If found: Update `Review.assigned_to`, `Review.assigned_by`, and `Review.assigned_by_at`
   - If not found: Log warning and skip assignment update
4. **State Transition Behavior:**
   - **When ADO moves to "Review":** Assignment switches from Assignee → Reporter
   - **When ADO moves out of "Review":** Assignment reverts to Reporter → Assignee
5. **Manual Override:** Disabled when ADO is linked (assignment field becomes read-only in UI)

## 3. Authentication Method
Azure DevOps uses Basic Auth for PAT:
*   **Username:** Any string (commonly "")
*   **Password:** `<YOUR_PAT>`

The PAT must be Base64‑encoded for the HTTP header.
**Header Format:** `Authorization: Basic BASE64(:PAT)`

> **Security Note:** Do not hardcode PATs. Use environment variables.

## 4. API Endpoints & Operations

### 4.1 Base URL
`https://dev.azure.com/{organization}/{project}/_apis/`

### 4.2 Create/Update Work Item
**Method:** `PATCH`
**URL:** `https://dev.azure.com/{org}/{project}/_apis/wit/workitems/${type}?api-version=7.1`
**Content-Type:** `application/json-patch+json`

**Payload Example:**
```json
[
  {
    "op": "add",
    "path": "/fields/System.Title",
    "value": "[SSDLC] Security Review: Authentication Module"
  },
  {
    "op": "add",
    "path": "/fields/System.Description",
    "value": "Security review for feature. Status: In Progress. View details in SSDLC Portal."
  }
]
```

## 5. Implementation Requirements

### 5.1 Trigger Points
1.  **On Review Creation:** Create a corresponding ADO Task if "Sync to ADO" is enabled.
2.  **On Status Change:** Update the ADO Task state when the `Review.status` transitions (e.g., from `Started` to `Approved`).
3.  **On Comment:** Append portal comments to the ADO Work Item discussion thread.
4.  **On Sync (NEW):** Fetch latest ADO data and update review assignment based on state:
    - Implemented in: `get_review_ado_data()` and `bulk_sync_ado()` functions
    - Triggers: Manual sync button, review form load, team dashboard sync
    - Updates: Status, assignment, time tracking, comments

### 5.2 Required Scopes
The PAT must have the following scopes:
*   **Work Items:** Read, Write, & Manage

### 5.3 Code Implementation Locations
**Backend (Python/Django):**
- `core/views_ui.py`:
  - `get_review_ado_data(request, review_id)`: Individual review sync with Reporter logic
  - `bulk_sync_ado(request, team_id)`: Bulk team dashboard sync with Reporter logic
- `core/utils/ado_client.py`: ADO API client for work item operations

**Frontend (JavaScript):**
- `templates/reviews/review_form.html`: 
  - ADO sync button handler
  - Auto-reload after sync
  - Disabled assignment field when ADO linked

**Key Code Snippets:**
```python
# Reporter assignment logic
reporter_email = fields.get('Custom.Reporter', {}).get('uniqueName')
assignee_email = fields.get('System.AssignedTo', {}).get('uniqueName')

if mapped_status == 'review':
    assigned_to_email = reporter_email  # Use Reporter when in Review
else:
    assigned_to_email = assignee_email  # Use Assignee for other states

# User matching (email only)
user = User.objects.filter(email__iexact=assigned_to_email).first()
```

## 6. Testing & Validation
Use the following test parameters:
*   **Organization:** `Syncfusion-General`
*   **Project:** `Application Security`
*   **Test Work Item ID:** `771082`

**Example cURL for Verification:**
```bash
curl -u :<PAT> \
  -H "Content-Type: application/json" \
  "https://dev.azure.com/Syncfusion-General/Application%20Security/_apis/wit/workitems/771082?api-version=7.1"
```
