# Scan Reports Feature Specification

**Version**: 1.0  
**Date**: July 1, 2026  
**Status**: PENDING IMPLEMENTATION  
**Priority**: HIGH

---

## 1. Executive Summary

This feature enables users to create, manage, and track **security scan reports** linked to Features. Each scan report contains multiple findings discovered through security scanning tools, with rich metadata for tracking remediation status, team justifications, and AppSec validation.

**Key Entities**:
- **ScanReport**: Container for a set of findings (e.g., SAST scan result, DAST scan result)
- **Finding**: Individual security issue within a report (e.g., SQL Injection vulnerability)
- **FindingComment**: Audit trail with rich text, image uploads, user tracking

---

## 2. Data Model

### 2.1 ScanReport Model
**Purpose**: Groups multiple findings from a single security scan

```
ScanReport (NEW)
├── UUID: primary_key
├── feature: ForeignKey(Feature)
├── name: CharField (max 255) [e.g., "SAST Scan - Q2 2026"]
├── description: TextField [nullable]
├── scan_date: DateTimeField
├── created_by: ForeignKey(User) [for audit]
├── created_at: DateTimeField (auto_now_add)
├── updated_at: DateTimeField (auto_now)
├── status: ChoiceField ["open", "in_review", "resolved", "archived"]
├── history: HistoricalRecords (django-simple-history) [auto-audited]
└── Unique Constraint: (feature, name) - prevent duplicate names per feature
```

**Relationships**:
- 1 Feature → N ScanReports (1:N)
- 1 ScanReport → N Findings (1:N)

---

### 2.2 Finding Model
**Purpose**: Individual security issue found in a report

```
Finding (NEW)
├── UUID: primary_key
├── scan_report: ForeignKey(ScanReport, on_delete=CASCADE)
├── title: CharField (max 255) [e.g., "SQL Injection in Login Form"]
├── severity: ChoiceField ["critical", "high", "medium", "low", "info"]
├── pr_link: URLField [nullable, e.g., GitHub PR URL]
├── fix_pr: URLField [nullable, e.g., Fix PR URL]
├── issue_details: TextField [RichTextField - supports markdown, code blocks, images]
├── status: ChoiceField ["Open", "In-Progress", "Fixed", "False positive", "Dev team pending"]
├── assigned_to: ForeignKey(User, null=True, blank=True) [null = bulk managed]
├── dev_team_justification: TextField [RichTextField - images, code, links]
├── appsec_validation: TextField [RichTextField - images, code, links]
├── created_by: ForeignKey(User)
├── created_at: DateTimeField (auto_now_add)
├── updated_at: DateTimeField (auto_now)
├── history: HistoricalRecords [auto-audited with user, timestamp, action]
└── Media Root: media/findings/{feature_uuid}/{scan_report_uuid}/{finding_uuid}/
```

**Relationships**:
- N Findings → 1 ScanReport (N:1, cascade delete)
- Each Finding can have multiple uploaded images (stored in Finding-specific folder)

---

### 2.3 FindingComment Model (Optional, for future audit trail UI)
**Purpose**: Rich text comments with image support (already handled by History)

*Note: Rich text fields (dev_team_justification, appsec_validation) are tracked via HistoricalRecords. Additional comments can be added here if needed for nested discussions.*

---

## 3. Feature Requirements

### 3.1 Feature Detail Page (Updates to existing Feature view)
**Changes to existing Feature detail page**:
- Add **"Scan Reports"** hyperlink (if scan reports exist for this feature)
- Add **"+ Create Scan Report"** button next to existing "+ Create Review" button
- Display count of scan reports

**UI Element**:
```
Feature: User Authentication Module
Status: In Development
...

[+ Create Review]  [+ Create Scan Report]  [📄 Scan Reports (2)]
```

---

### 3.2 Scan Reports List View (NEW)
**Route**: `/features/{feature_uuid}/scan-reports/`

**Features**:
1. **List Display**:
   - Column 1: Scan Report Name
   - Column 2: Scan Date
   - Column 3: Finding Count
   - Column 4: Status (open, in_review, resolved, archived)
   - Column 5: Created By (user name)
   - Column 6: Actions (View, Edit, Delete)

2. **Filters** (Top of page):
   - Filter by Status
   - Filter by Date Range (scan_date)
   - Filter by Created By (user dropdown)

3. **Actions**:
   - **View**: Navigate to Report Detail (Findings List)
   - **Edit**: Edit ScanReport metadata (name, description, status)
   - **Delete**: Hard delete report + cascade delete all findings + delete media folder hierarchy
   - **Create New**: Form to create new ScanReport

4. **Bulk Operations**:
   - Checkbox select multiple reports
   - Bulk status change (open → resolved, etc.)
   - Bulk delete

---

### 3.3 Scan Report Detail View (Findings List) (NEW)
**Route**: `/scan-reports/{scan_report_uuid}/`

**Display**:
1. **Report Metadata** (Top Section):
   - Report Name, Description, Scan Date, Status
   - Back button to Scan Reports list
   - Edit Report button

2. **Status Percentage Bar** (Findings summary):
   ```
   Findings Status Distribution:
   [====|===|==|===========] 
   Open: 3 (23%) | In-Progress: 2 (15%) | Fixed: 6 (46%) | False positive: 2 (15%) | Dev team pending: 1 (8%)
   ```

3. **Findings Table**:
   - Column 1: Title (hyperlinked to Finding Detail)
   - Column 2: Severity (color-coded: critical=red, high=orange, etc.)
   - Column 3: Status
   - Column 4: Assigned To (user name or "Unassigned")
   - Column 5: Actions (View, Edit, Delete)

4. **Filters** (Above table):
   - Filter by Severity
   - Filter by Status
   - Filter by Assigned To

5. **Bulk Operations**:
   - Checkbox select multiple findings
   - Bulk assign to user
   - Bulk status change
   - **Bulk Export as CSV** (title, severity, PR link, status, assigned_to, created_date)

6. **Actions**:
   - **View**: Navigate to Finding Detail
   - **Edit**: Edit Finding metadata (only title, severity, pr_link, fix_pr; not rich text fields)
   - **Delete**: Hard delete finding + delete media folder for that finding
   - **Add New Finding**: Form to add new finding to this report

---

### 3.4 Finding Detail View (NEW)
**Route**: `/findings/{finding_uuid}/`

**Display**:
1. **Finding Header** (Read-only section):
   - Title, Severity (badge), Status (editable dropdown)
   - PR Link (hyperlinked)
   - Fix PR Link (hyperlinked)
   - Assigned To (dropdown to change)
   - Back button to Report Findings list

2. **Read-Only Fields**:
   - Created By (user name)
   - Created Date (timestamp)
   - Last Updated By (from history)
   - Last Updated Date (from history)

3. **Issue Details** (RichTextField - READ ONLY in detail view):
   - Display rendered content (images, code blocks, links)
   - Show image uploads organized by date/timestamp
   - Option to edit inline or navigate to edit form

4. **Dev Team Justification** (RichTextField - EDITABLE):
   - Support image paste from clipboard → auto-upload to media folder
   - Support code blocks, links, formatting
   - Show user edit history (who edited, when, what changed)
   - Edit button to toggle edit mode

5. **AppSec Validation** (RichTextField - EDITABLE):
   - Same as Dev Team Justification
   - Separate audit trail

6. **Comments Section** (History Timeline):
   - Display full audit trail from HistoricalRecords
   - Show: User, Timestamp, Action (created/updated/deleted field)
   - For rich text edits, show "field changed"

7. **Media Gallery** (Inside Finding folder):
   - Display all uploaded images for this finding
   - Option to delete individual images
   - Drag-drop to reorder (optional)

---

### 3.5 Finding Edit Form (NEW)
**Route**: `/findings/{finding_uuid}/edit/`

**Editable Fields**:
- Title
- Severity (dropdown)
- PR Link
- Fix PR Link
- Status (dropdown: Open, In-Progress, Fixed, False positive, Dev team pending)
- Assigned To (user dropdown, nullable)
- Issue Details (RichTextField with image paste support)
- Dev Team Justification (RichTextField with image paste support)
- AppSec Validation (RichTextField with image paste support)

**On Save**:
- Update Finding model
- Capture change in HistoricalRecords with user info
- Create/move/delete images as needed in media folder

---

### 3.6 Create ScanReport Form (NEW)
**Route**: `/features/{feature_uuid}/scan-reports/create/`

**Form Fields**:
- Name (CharField, max 255)
- Description (TextField, optional)
- Scan Date (DateTimeField)
- Status (ChoiceField, default="open")

**On Save**:
- Create ScanReport object
- Redirect to Findings List view for that report
- Option to add findings immediately after creation

---

### 3.7 Create Finding Form (NEW)
**Route**: `/scan-reports/{scan_report_uuid}/findings/create/`

**Form Fields**:
- Title (CharField, max 255)
- Severity (ChoiceField: critical, high, medium, low, info)
- PR Link (URLField, optional)
- Fix PR Link (URLField, optional)
- Issue Details (RichTextField)
- Status (ChoiceField, default="Open")
- Assigned To (ForeignKey User, optional)
- Dev Team Justification (RichTextField, optional)
- AppSec Validation (RichTextField, optional)

**On Save**:
- Create Finding object
- Create media folder: `media/findings/{feature_uuid}/{scan_report_uuid}/{finding_uuid}/`
- Process and store uploaded images
- Redirect to Finding Detail view

---

## 4. Media Management & File Structure

### 4.1 Folder Hierarchy
```
media/
└── findings/
    └── {feature_uuid}/
        └── {scan_report_uuid}/
            └── {finding_uuid}/
                ├── images/
                │   ├── 2026_07_01_143022_screenshot_1.png
                │   ├── 2026_07_01_143105_code_snippet.jpg
                │   └── 2026_07_01_143200_error_trace.png
                └── metadata.json [optional: image metadata]
```

**Naming Convention**: `{YYYY_MM_DD_HHMMSS}_{description}.{ext}`

### 4.2 Image Upload Handling
1. **Clipboard Paste**:
   - Detect paste event in RichTextField
   - Convert clipboard image to PNG/JPG
   - Auto-upload to Finding folder
   - Insert image link/embed in rich text field
   - Store in HistoricalRecords

2. **Drag-Drop Upload**:
   - Allow drag-drop of image files
   - Same auto-upload flow
   - Validate file types (PNG, JPG, GIF, WebP, SVG)

3. **File Size**: No limit specified, handle large files gracefully

---

### 4.3 Cascade Deletion
**On Feature Delete**:
- Delete all ScanReports for feature
- Delete all Findings for all reports
- Delete entire `media/findings/{feature_uuid}/` folder

**On ScanReport Delete**:
- Delete all Findings for report
- Delete `media/findings/{feature_uuid}/{scan_report_uuid}/` folder

**On Finding Delete**:
- Delete `media/findings/{feature_uuid}/{scan_report_uuid}/{finding_uuid}/` folder

**On Individual Image Delete**:
- Delete only that image file from folder
- Keep Finding folder if other images exist

---

## 5. Rich Text Field Implementation

### 5.1 Rich Text Editor
**Library Recommendation**: `django-ckeditor` or `django-crispy-forms` with Quill/TinyMCE

**Features**:
- Image paste from clipboard
- Code block support with syntax highlighting
- Link insertion with URL validation
- Text formatting (bold, italic, underline, strikethrough)
- Bullet/numbered lists
- Headings (H1-H6)

### 5.2 Image Paste Flow
```
User Action: Paste image from clipboard in RichTextField
↓
JavaScript event handler: onPaste
↓
Convert clipboard item to Blob
↓
POST /api/upload-image/ (ajax)
↓
Backend: Save to media/findings/{feature_uuid}/{scan_report_uuid}/{finding_uuid}/
↓
Return: Image URL
↓
Insert: <img src="/media/findings/..."> into RichTextField
↓
Save Finding with rich text content
↓
HistoricalRecords captures change with user + timestamp
```

---

## 6. Audit & History

### 6.1 Automatic Audit Logging (via django-simple-history)
Every change to Finding, ScanReport is automatically tracked:
- **What changed**: Field name + old value + new value
- **Who changed it**: User UUID + username
- **When changed it**: Exact timestamp
- **Action type**: created, updated, deleted

### 6.2 History View in Finding Detail
Display timeline showing:
```
[User] [Action] [When] [Details]
─────────────────────────────────
user@app.com | Updated "status" from "Open" → "In-Progress" | 2026-07-01 14:35:22 | (reason in comment?)
user@app.com | Updated "dev_team_justification" field | 2026-07-01 14:32:10 | (text diff shown)
user@app.com | Created Finding | 2026-07-01 10:15:00 | Title: "SQL Injection"
```

---

## 7. Bulk Operations

### 7.1 Bulk Status Update
**UI**: Multi-select findings → Dropdown "Change Status to..." → Bulk action

**Result**:
- All selected findings status updated
- Each update logged in HistoricalRecords with user info
- Audit trail shows bulk update timestamp range

### 7.2 Bulk Assign to User
**UI**: Multi-select findings → Dropdown "Assign to..." → Bulk action

**Result**:
- All selected findings assigned_to field updated
- Each update logged in HistoricalRecords

### 7.3 Bulk Export to CSV
**UI**: Report Findings List → "Export to CSV" button

**CSV Columns**:
- Finding Title
- Severity
- Status
- PR Link
- Fix PR Link
- Assigned To (username)
- Created Date
- Created By (username)
- Last Updated Date
- Issue Details (first 100 chars)

**File Name**: `{feature_name}_{scan_report_name}_{export_date}.csv`

---

## 8. User Roles & Permissions

### 8.1 Access Control (Current: Any user can CRUD)
- **All users**: Can view, create, edit, delete ScanReports and Findings
- **Audit requirement**: Every change logged with user UUID + username + exact timestamp

### 8.2 Field-Level Edit Permissions (Future Enhancement, NOT in scope)
- Currently: All fields editable by any user
- Future: Restrict "Dev Team Justification" to assigned engineer
- Future: Restrict "AppSec Validation" to AppSec team
- **Currently**: Audit alone provides accountability

---

## 9. Status Lifecycle & Transitions

### 9.1 Finding Status Options
- **"Open"**: Initial state, issue identified, not yet addressed
- **"In-Progress"**: Work is ongoing to fix/investigate
- **"Fixed"**: Issue resolved, fix PR merged or remediation complete
- **"False positive"**: Issue is not actually a security problem
- **"Dev team pending"**: Waiting on development team for response

### 9.2 Status Transitions
**No restrictions**: Any user can change any status to any other status at any time.
- Every transition logged with user + timestamp + old status + new status

---

## 10. UI/UX Requirements

### 10.1 Design Framework
- Bootstrap 5 (consistent with existing SSDLC Portal)
- Responsive (mobile, tablet, desktop)
- Color-coded severity badges (critical=red, high=orange, medium=yellow, low=green, info=blue)

### 10.2 Navigation
- Breadcrumb: Dashboard → Projects → Project Detail → Feature Detail → Scan Reports → Report Detail → Finding Detail
- Back buttons on every detail page

### 10.3 Notifications
- No push notifications (out of scope)
- Success/error messages in toast/alert format after CRUD operations

---

## 11. Data Validation

### 11.1 ScanReport Validation
- Name: Required, max 255 chars, unique per feature
- Scan Date: Required, cannot be future date
- Status: Required, must be in allowed choices

### 11.2 Finding Validation
- Title: Required, max 255 chars, unique per report (optional?)
- Severity: Required, must be in allowed choices
- Status: Required, must be in allowed choices
- PR Link: Valid URL format (regex) if provided
- Fix PR Link: Valid URL format (regex) if provided

---

## 12. Implementation Phases (5 Tasks)

See `task.md` for detailed breakdown:

1. **Task 1**: Model Layer - Create ScanReport, Finding models with migrations, signals
2. **Task 2**: Forms & Admin - Create forms.py entries, Django admin configuration
3. **Task 3**: Media Management - Image upload/paste handling, cascade deletion
4. **Task 4**: Web UI - Templates and views (list, detail, create, edit)
5. **Task 5**: Integration & Polish - Link to Feature, status bar, CSV export, final testing

---

## 13. Dependencies & Tech Stack

**Existing**:
- Django 5.0
- Django REST Framework
- django-simple-history (already in requirements.txt)
- PostgreSQL

**New Dependencies** (to add):
- `django-ckeditor` (or TinyMCE via CDN)
- `pillow` (image processing for clipboard paste)

**Settings Changes**:
- Add CKEDITOR_CONFIGS to settings.py
- Add MEDIA_URL, MEDIA_ROOT for image storage
- Add FILE_UPLOAD_MAX_MEMORY_SIZE (default: 2.5MB, increase if needed)

---

## 14. Testing Checklist

- [ ] Create ScanReport for a feature
- [ ] Create Finding with image paste from clipboard
- [ ] Edit Finding, change status, verify history
- [ ] Delete Finding, verify media folder deleted
- [ ] Bulk update findings status
- [ ] Export findings to CSV
- [ ] Delete ScanReport, verify all findings + images deleted
- [ ] Delete Feature, verify all scan reports + findings + images deleted
- [ ] Verify audit trail for all operations
- [ ] Test on mobile/tablet/desktop

---

## 15. Future Enhancements (Out of Scope)

- Integration with SAST/DAST tools (SonarQube, Burp, etc.)
- Automated findings import
- Dashboard with metrics and trends
- Email notifications to assigned users
- Custom finding templates
- Severity/risk scoring algorithm
- SLA tracking for remediation

---

**Document Version**: 1.0  
**Last Updated**: July 1, 2026  
**Author**: AI Agent  
**Status**: READY FOR IMPLEMENTATION
