# Specification: BoldDesk to SSDLC Portal Integration

## Objective

Create a scheduled job within a Python Django application to poll BoldDesk for new tickets based on a specific filter, and for each new ticket:

- Create a corresponding Feature in the SSDLC portal
- Create sub-tickets in BoldDesk
- Update the original master ticket

---

## 1. System Components

| Component | Description |
|-----------|-------------|
| **SSDLC Portal** | A Python Django application. This application will host the scheduler and the integration logic. |
| **BoldDesk** | The source ticketing system, accessed via its REST API. |

---

## 2. Core Process: Scheduled Polling

- A scheduler within the Django application must be implemented to trigger the integration logic at a configurable interval.
- This process will be **one-way**: the SSDLC Portal will initiate all communication to the BoldDesk API.

---

## 3. Detailed Workflow

Upon each trigger of the scheduled job, the following sequence must be executed:

### 3.1 Filter & Retrieve Tickets from BoldDesk

1. Construct and execute an API request to the BoldDesk search endpoint.
2. The search query must filter tickets based on a pre-defined criterion.
3. Store the list of retrieved tickets.

### 3.2 Iterate and Process Each Ticket

For each ticket object retrieved in the previous step, perform the following actions:

#### a) Create SSDLC Feature

1. Instantiate a new "Feature" object within the SSDLC application's database.
2. Map and populate the fields of this new Feature using data from the BoldDesk ticket object.

#### b) Create Sub-Tickets in BoldDesk

1. Construct and execute one or more API requests to the BoldDesk tickets endpoint to create new child tickets.
2. The details for these sub-tickets should be derived from the original master ticket's data.

#### c) Update Master Ticket in BoldDesk

1. Construct and execute an API request to update the original master ticket.
2. This update must change the ticket's state to prevent it from being processed again by the next scheduled run (e.g., remove tag `NOC-Unprocessed`, add tag `NOC-Processed`).

---

## 4. Configuration (FINALIZED)

### A. Configuration Variables

| Variable | Value / Location | Description |
|----------|----------|-------------|
| `BOLDDESK_API_KEY` | `.env` file as `BOLDDESK_API_KEY` | API key for authenticating with BoldDesk. |
| `BOLDDESK_API_ENDPOINT` | Hardcoded as `https://vapt.bolddesk.com/api/v1` | Base URL for the BoldDesk API. |
| `SCHEDULE_INTERVAL` | **Every 2 hours** | Default interval for the scheduler. |
| `TICKET_FILTER` | Hardcoded as `ticketTypeName=NOC&status=Open` | Filter for new tickets to process. |

### B. Feature Creation Rules

- **Feature Title Format**: `{BoldDeskTicketID} - {Ticket Subject}` (e.g., `2203433 - Security Audit Required`)
- **Deduplication**: Check if Feature title begins with BoldDesk ticket ID to prevent reprocessing
- **Project Assignment**: Mapped from BoldDesk ticket's `Product/Platform` field with alias support
- **Team/User Assignment**: **None** - Only reviews will have assignees
- **Default Values**: 
  - Category: `General Security`
  - Type: `NOC`
  - Requested By: `Development Team`

### C. Ticket Update After Processing

After successfully creating an SSDLC Feature:
1. Add a temporary message to the BoldDesk ticket: `"Feature created in SSDLC Portal: [Feature URL]"`
2. Set BoldDesk ticket status to: `"in-queue"`

**Bi-directional Sync (Automatic)**:
- When SSDLC Feature status changes to `in-progress`, automatically update the corresponding BoldDesk ticket status to `in-progress`

### C1. Scheduler Control: "Run Now" Option

The scheduler provides two execution modes:

1. **Automatic/Scheduled**: Runs at the configured interval (default: every 2 hours)
2. **Manual/Run Now**: Executes immediately when triggered by admin via Django Admin UI
   - Button label: "Run Now"
   - Location: BoldDesk Sync Schedule change form
   - Behavior: Queues a background job to execute immediately (does not block UI)

### D. Error Handling

- If Feature creation fails, log error details in scheduler logs
- **Do NOT** mark ticket as processed
- Ticket will be retried on the next scheduler run

### E. Sub-Tickets

**Not required for this phase.** Can be implemented in a future release.

### F. Field Mappings (FINALIZED)

| SSDLC Feature Field | BoldDesk Ticket Field | Mapping Logic | Notes |
|---------------------|-----------------------|---------------|-------|
| **`name`** (Title) | `subject` | `{ticket_id} - {subject}` | Format: `2203433 - Security Audit Required` |
| **`description`** | `description` | Direct mapping | BoldDesk ticket description |
| **`project`** | `Product/Platform` | Lookup with alias support | Maps to SSDLC Project (with aliases) |
| **`feature_type`** | `Feature Type` | Mapping with alias support | Multi-value alias support |
| **`severity`** | `Priority` | Mapping with alias support | Maps to (Critical, High, Medium, Low, Info) |
| **`complexity`** | `Feature Type` | Conditional logic | See **Complexity Logic** below |
| **`is_noc_feature`** | Fixed | Always `True` | NOC ticket flag |
| **`status`** | Fixed | Always `draft` | Initial status |
| **`release`** | `Release Version` + `Planned Release Date` | Auto-create or lookup | Version string from ticket |
| **`planned_start_date`** | N/A | Empty (NULL) | Not set during creation |
| **`planned_release_date`** | `Planned Release Date` | Direct mapping | DateTime field from ticket |
| **`NocDoc_url`** | N/A | Empty (NULL) | Can be added manually later |
| **`urls`** | N/A | Fixed format | `[{"name": "Noc Ticket", "url": "{bolddesk_ticket_link}"}]` |

### G. Complexity Logic (Conditional)

Complexity is determined **only** during ticket creation based on the `Feature Type` field:

```
if ticket.feature_type == "Minor Changes":
    complexity = "micro"
elif ticket.feature_type == "Feature":
    complexity = "medium"
else:
    complexity = "medium"  # Default fallback
```

### H. Alias Support (Required Implementation)

The following fields require **alias mapping** to handle variations in BoldDesk ticket values:

1. **Project Alias**: Map BoldDesk `Product/Platform` values → SSDLC Project names
   - Example: `"Platform-A"` → Project `"Platform A"`
   
2. **Feature Type Alias**: Map BoldDesk `Feature Type` values → SSDLC Feature Type choices
   - Example: `"New Feature"` → `"Feature"`
   
3. **Severity/Priority Alias**: Map BoldDesk `Priority` values → SSDLC Severity choices
   - Example: `"P1"` → `"Critical"`, `"P2"` → `"High"`

**Storage**: Aliases are stored in Django Admin as configuration records (to be designed)



# Bold Desk API details 

1. List and Filter Tickets
Used to find new tickets that need to be processed by your SSDLC application.

Endpoint: GET /api/v1/tickets
Purpose: Retrieves a collection of tickets based on filter criteria.
Key Query Parameters:
ticketTypeName: (string) Filter by the name of the ticket type (e.g., NOC).
status: (string) Filter by the ticket's current status (e.g., Open).
Example:
curl "https://{your_domain}.bolddesk.com/api/v1/tickets?ticketTypeName=NOC&status=Open" \
  -H "Authorization: {YOUR_API_KEY}"
2. Get a Single Ticket
Used to retrieve the full details, including all custom fields, for a specific ticket identified in the previous step.

Endpoint: GET /api/v1/tickets/{ticketId}
Purpose: Fetches the complete data for a single ticket by its ID.
Example:
curl "https://{your_domain}.bolddesk.com/api/v1/tickets/123" \
  -H "Authorization: {YOUR_API_KEY}"
3. Create a Ticket
Used to create new sub-tickets in BoldDesk after the corresponding feature is created in your SSDLC portal.

Endpoint: POST /api/v1/tickets
Purpose: Creates a new ticket.
Request Body: A JSON object defining the new ticket's properties.
Example:
curl -X POST "https://{your_domain}.bolddesk.com/api/v1/tickets" \
  -H "Authorization: {YOUR_API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{
        "subject": "SSDLC Sub-Task for Master Ticket #123",
        "description": "Task details here.",
        "requesterEmail": "ssdlc-portal@syncfusion.com",
        "status": "Open",
        "groupId": 12345
      }'
4. Update a Ticket
Used to change the status of the original master ticket to ensure it is not processed again by the scheduler.

Endpoint: PUT /api/v1/tickets/{ticketId}
Purpose: Modifies the properties of an existing ticket.
Request Body: A JSON object containing the fields to be updated.
Example:
curl -X PUT "https://{your_domain}.bolddesk.com/api/v1/tickets/123" \
  -H "Authorization: {YOUR_API_KEY}" \
  -H "Content-Type: application/json" \
  -d '{"status": "In Progress"}'