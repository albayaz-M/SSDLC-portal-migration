# Scan Reports Feature - Implementation Tasks (5 Steps)

**Project**: SSDLC Portal - Scan Reports Feature  
**Total Tasks**: 5  
**Estimated Effort**: ~40-50 hours  
**Priority**: HIGH  
**Spec Reference**: `Docs/SCAN_REPORTS_FEATURE_SPEC.md`

---

## 📋 Task 1: Model Layer & Migrations

**Duration**: ~6-8 hours  
**Spec Sections**: 2 (Data Model), 15 (Dependencies)

### Objective
Create Django models for ScanReport and Finding with full audit logging via django-simple-history.

### Implementation Checklist

#### Models Setup
- [x] Add ScanReport model to `core/models.py` with fields:
  - [x] feature (ForeignKey to Feature)
  - [x] name (CharField, max 255)
  - [x] description (TextField, nullable)
  - [x] scan_date (DateTimeField)
  - [x] status (ChoiceField: open, in_review, resolved, archived)
  - [x] created_by (ForeignKey to User)
  - [x] created_at (DateTimeField, auto_now_add)
  - [x] updated_at (DateTimeField, auto_now)
  - [x] history (HistoricalRecords)
  - [x] Unique constraint: (feature, name)

- [x] Add Finding model to `core/models.py` with fields:
  - [x] scan_report (ForeignKey to ScanReport, CASCADE)
  - [x] title (CharField, max 255)
  - [x] severity (ChoiceField: critical, high, medium, low, info)
  - [x] pr_link (URLField, nullable)
  - [x] fix_pr (URLField, nullable)
  - [x] issue_details (TextField)
  - [x] status (ChoiceField: Open, In-Progress, Fixed, False positive, Dev team pending)
  - [x] assigned_to (ForeignKey to User, nullable)
  - [x] dev_team_justification (TextField, nullable)
  - [x] appsec_validation (TextField, nullable)
  - [x] created_by (ForeignKey to User)
  - [x] created_at (DateTimeField, auto_now_add)
  - [x] updated_at (DateTimeField, auto_now)
  - [x] history (HistoricalRecords)

#### Field Validators
- [x] Add validator for PR Link (valid URL format)
- [x] Add validator for Fix PR Link (valid URL format)
- [x] Add validator for Scan Date (not future date)
- [x] Add validator for Name (max 255 chars, unique per feature)
- [x] Add validator for Title (max 255 chars)

#### Migrations & Database
- [x] Run `python manage.py makemigrations core`
- [x] Verify migration file created in `core/migrations/`
- [x] Run `python manage.py migrate core`
- [x] Verify no migration errors
- [x] Check PostgreSQL for new tables

#### Django Admin Setup
- [x] Register ScanReport in `core/admin.py` with:
  - [x] list_display: name, feature, scan_date, status, created_by
  - [x] list_filter: status, scan_date, feature
  - [x] readonly_fields: created_by, created_at, updated_at
  - [x] fieldsets for organization
  - [x] history link in admin

- [x] Register Finding in `core/admin.py` with:
  - [x] list_display: title, severity, status, assigned_to, scan_report
  - [x] list_filter: severity, status, scan_report
  - [x] readonly_fields: created_by, created_at, updated_at
  - [x] fieldsets for organization
  - [x] search_fields: title, issue_details

#### Signal Handlers
- [x] Update `core/signals.py` to auto-set created_by on ScanReport creation
- [x] Update `core/signals.py` to auto-set created_by on Finding creation
- [x] Add signal for cascade media deletion on Finding delete (placeholder for Task 3)
- [x] Add signal for cascade media deletion on ScanReport delete (placeholder for Task 3)
- [x] Add signal for cascade media deletion on Feature delete (placeholder for Task 3)

#### Testing Task 1
- [x] Models have all required fields (verify via Django shell)
- [x] Migrations created and applied successfully
- [ ] Models appear in Django admin at http://localhost:8000/admin/
- [ ] Can create ScanReport in admin
- [ ] Can create Finding in admin
- [ ] History tracking works in admin (see "History" tab)
- [ ] created_by auto-populated in admin
- [x] Unique constraint (feature, name) enforced on ScanReport
- [x] Cascade deletion works (delete ScanReport → Findings deleted)
- [x] Status choices display correctly in admin dropdowns

### Spec References
- Section 2: Data Model (ScanReport, Finding models)
- Section 9: Status Lifecycle
- Section 14: Testing Checklist

### Notes
- **RichTextField**: Use Django's TextField for now; ckeditor added in Task 4
- **created_by field**: Auto-populated by signal (pre_save)
- **Status choices**: Define as tuple in model Meta class

---

## 📋 Task 2: Forms & Django Admin Interface

**Duration**: ~6-8 hours  
**Spec Sections**: 3.6 (ScanReport Form), 3.7 (Finding Form), 15 (Dependencies)

### Objective
Create ModelForms for ScanReport and Finding, and enhance Django admin with bulk actions.

### Implementation Checklist

#### Create ModelForms
- [x] Create `ScanReportForm` in `core/forms.py`:
  - [x] Model = ScanReport
  - [x] Fields: name, description, scan_date, status
  - [x] Widgets: Customize date picker for scan_date
  - [x] Add clean_name() validation
  - [x] Add clean_scan_date() to prevent future dates

- [x] Create `FindingForm` in `core/forms.py`:
  - [x] Model = Finding
  - [x] Fields: title, severity, pr_link, fix_pr, issue_details, status, assigned_to, dev_team_justification, appsec_validation
  - [x] Widgets: Make title as required CharField
  - [x] Add clean_pr_link() validation (valid URL)
  - [x] Add clean_fix_pr() validation (valid URL)
  - [x] Textarea for all TextField fields (will upgrade to ckeditor in Task 4)

#### Admin Configuration (Already started in Task 1)
- [x] Enhance ScanReportAdmin in `core/admin.py`:
  - [x] form = ScanReportForm
  - [x] Add ScanReportInline for use in FeatureAdmin
  - [x] Add custom list_display formatting (e.g., colored status badges)

- [x] Enhance FindingAdmin in `core/admin.py`:
  - [x] form = FindingForm
  - [x] Add FindingInline for use in ScanReportAdmin
  - [x] Add custom list_display formatting (e.g., colored severity badges)
  - [x] Add readonly_fields display method for created_by name

#### Admin Bulk Actions
- [x] Add admin action: `change_finding_status_to_fixed` to FindingAdmin
- [x] Add admin action: `change_finding_status_to_open` to FindingAdmin
- [x] Add admin action: `bulk_assign_to_engineer` to FindingAdmin (with dropdown)
- [x] Add admin action: `bulk_delete_findings` to FindingAdmin

#### Form Validation
- [x] Test ScanReportForm with invalid data:
  - [x] Duplicate name for same feature (should fail unique constraint)
  - [x] Future scan_date (should fail validation)
  - [x] Empty name (should fail required)
  - [x] Empty status (should fail required)

- [x] Test FindingForm with invalid data:
  - [x] Invalid PR Link URL format (should fail validation)
  - [x] Invalid Fix PR Link URL format (should fail validation)
  - [x] Empty title (should fail required)
  - [x] Empty severity (should fail required)



### Spec References
- Section 3.6: Create ScanReport Form
- Section 3.7: Create Finding Form
- Section 6: Audit & History

### Notes
- **Form Widgets**: Use Django's built-in widgets (DateTimeInput, Select, Textarea)
- **URL Validation**: Use django.core.validators.URLValidator
- **Bulk Actions**: Use Django admin action decorator @admin.action(description="...")

---

## 📋 Task 3: Media Management & Backend Image Upload/Cascade Deletion

**Duration**: ~10-12 hours  
**Spec Sections**: 4 (Media Management), 5.2 (Image Paste Flow)

### Objective
Implement image upload handling for clipboard paste, drag-drop, and cascade deletion of media folders.

### Implementation Checklist

#### Dependencies Setup
- [x] Add `pillow` to `requirements.txt`
- [x] Add `django-ckeditor` to `requirements.txt`
- [x] Run `pip install -r requirements.txt`
- [x] Verify packages installed: `pip list | grep -E "pillow|ckeditor"`

#### Settings Configuration
- [x] Update `ssdlc_project/settings.py`:
  - [x] Add `MEDIA_URL = '/media/'`
  - [x] Add `MEDIA_ROOT = os.path.join(BASE_DIR, 'media')`
  - [x] Add `'ckeditor'` to INSTALLED_APPS
  - [x] Add CKEDITOR_CONFIGS dict with image upload settings
  - [x] Update FILE_UPLOAD_MAX_MEMORY_SIZE if needed
  - [x] Add `ALLOWED_IMAGE_EXTENSIONS = ['png', 'jpg', 'jpeg', 'gif', 'webp', 'svg']`

- [x] Update `ssdlc_project/urls.py`:
  - [x] Add media file serving for development: `urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)`
  - [x] Import `static` from django.conf

#### Media Handler Utility
- [x] Create `core/utils/media_handler.py` with functions:
  - [x] `get_finding_media_path(feature_uuid, scan_report_uuid, finding_uuid)` → returns folder path
  - [x] `get_report_media_path(feature_uuid, scan_report_uuid)` → returns folder path
  - [x] `get_feature_media_path(feature_uuid)` → returns folder path
  - [x] `create_finding_media_folder(feature_uuid, scan_report_uuid, finding_uuid)` → creates dirs if not exist
  - [x] `upload_finding_image(finding_uuid, feature_uuid, scan_report_uuid, image_file, description='')` → saves file with timestamp name, returns file path
  - [x] `delete_finding_media_folder(finding_uuid, feature_uuid, scan_report_uuid)` → removes entire folder
  - [x] `delete_report_media_folder(scan_report_uuid, feature_uuid)` → removes entire report folder
  - [x] `delete_feature_findings_media(feature_uuid)` → removes entire feature findings folder
  - [x] `validate_image_file(image_file)` → checks extension and returns True/False
  - [x] `generate_image_filename(description='')` → returns timestamp_description.ext format

#### Signal Handlers for Cascade Deletion
- [x] Update `core/signals.py`:
  - [x] Import `from core.utils.media_handler import delete_finding_media_folder, delete_report_media_folder, delete_feature_findings_media`
  - [x] Add @receiver(pre_delete, sender=Finding) signal:
    - [x] Extract finding.scan_report.feature_uuid, scan_report_uuid, finding_uuid
    - [x] Call delete_finding_media_folder()
  - [x] Add @receiver(pre_delete, sender=ScanReport) signal:
    - [x] Extract scan_report.feature_uuid, scan_report_uuid
    - [x] Call delete_report_media_folder()
  - [x] Add @receiver(pre_delete, sender=Feature) signal:
    - [x] Extract feature_uuid
    - [x] Call delete_feature_findings_media()
  - [x] Add error handling (log errors if folder deletion fails)

#### Image Upload API Endpoint
- [x] Create view in `core/views.py`:
  - [x] Create `FindingImageUploadView(APIView)` or use viewset action
  - [x] Endpoint: `POST /api/findings/{finding_uuid}/upload-image/`
  - [x] Accept: multipart/form-data with image file
  - [x] Validate: File type using media_handler.validate_image_file()
  - [x] Call: media_handler.upload_finding_image()
  - [x] Return: JSON `{ "success": true, "url": "/media/findings/..." }`
  - [x] Error cases: Return 400 for invalid file type, 404 for not found, 500 for errors

- [x] Update `core/urls.py`:
  - [x] Register route for FindingImageUploadView
  - [x] Pattern: `path('findings/<uuid:finding_uuid>/upload-image/', FindingImageUploadView.as_view(), name='finding-upload-image')`

#### Frontend JavaScript for Clipboard Paste
- [x] Create `static/js/image_upload.js`:
  - [x] Function `handleImagePaste(event, findingUuid)` to:
    - [x] Detect paste event
    - [x] Extract image from clipboard
    - [x] Convert to Blob
    - [x] Create FormData with image
    - [x] AJAX POST to `/api/findings/{findingUuid}/upload-image/`
    - [x] On success: Insert `<img src="...">` into editor
    - [x] On error: Show error message
    - [x] Show loading spinner while uploading

  - [x] Function `handleDragDrop(event, findingUuid)` to:
    - [x] Prevent default drag-drop
    - [x] Accept dropped files
    - [x] Validate is image
    - [x] AJAX POST same as paste
    - [x] Insert image URL into editor

- [x] Create `static/js/ckeditor_integration.js` (integrates with ckeditor image plugin)

#### Testing Task 3
- [ ] Verify media folder created: `media/findings/` exists
- [ ] Create Finding in admin:
  - [ ] Folder structure created: `media/findings/{feature_uuid}/{report_uuid}/{finding_uuid}/`
  - [ ] Subfolder `/images/` created inside finding folder

- [ ] Test image upload (via admin or AJAX):
  - [ ] Upload image to finding
  - [ ] File saved with correct naming: `2026_07_01_143022_screenshot.png`
  - [ ] File accessible at `/media/findings/...`
  - [ ] Image URL returned correctly

- [ ] Test cascade deletion:
  - [ ] Delete Finding in admin
  - [ ] Verify `media/findings/{feature_uuid}/{report_uuid}/{finding_uuid}/` folder deleted
  - [ ] Report folder still exists

  - [ ] Delete ScanReport in admin
  - [ ] Verify `media/findings/{feature_uuid}/{report_uuid}/` folder deleted
  - [ ] Feature folder still exists

  - [ ] Delete Feature in admin (if Feature delete exists)
  - [ ] Verify entire `media/findings/{feature_uuid}/` folder deleted

- [ ] Test image upload with invalid file:
  - [ ] Try uploading .txt, .exe, .pdf files
  - [ ] Should return 400 error with message "Invalid file type"

- [ ] Test folder hierarchy:
  - [ ] Multiple findings in one report
  - [ ] Multiple reports in one feature
  - [ ] Verify all subfolders created correctly

- [ ] Manual clipboard paste test (if possible):
  - [ ] Copy image to clipboard
  - [ ] Paste in textarea/editor field (browser console test)

### Spec References
- Section 4: Media Management & File Structure
- Section 5.2: Image Paste Flow

### Notes
- **Folder Naming**: `media/findings/{feature_uuid}/{scan_report_uuid}/{finding_uuid}/images/`
- **File Naming**: `YYYY_MM_DD_HHMMSS_{description}.{ext}`
- **Error Handling**: Catch exceptions in signal handlers to prevent cascading failures
- **Production**: Use cloud storage (S3) instead of local media folder (future enhancement)

---

## 📋 Task 4: Web UI - Templates & Views

**Duration**: ~12-15 hours  
**Spec Sections**: 3.2-3.7 (UI Views & Forms)

### Objective
Create web templates and views for all scan report functionality: list, detail, create, edit, delete.

### Implementation Checklist

#### Views in core/views_ui.py
- [x] Import necessary Django classes and models
- [x] Create `ScanReportListView(ListView)`:
  - [x] Model = ScanReport
  - [x] Get queryset filtered by feature_uuid
  - [x] Add context: feature object, filter_form
  - [x] Paginate by 10 items
  - [x] Handle GET parameters for filters

- [x] Create `ScanReportDetailView(DetailView)`:
  - [x] Model = ScanReport
  - [x] Get findings queryset for report
  - [x] Add context: findings list, filter_form
  - [x] Calculate status percentages for bar chart

- [x] Create `ScanReportCreateView(CreateView)`:
  - [x] Model = ScanReport
  - [x] Form = ScanReportForm
  - [x] Set feature_uuid from URL parameter
  - [x] Auto-set created_by from request.user
  - [x] Redirect to ScanReportDetailView on success

- [x] Create `ScanReportUpdateView(UpdateView)`:
  - [x] Model = ScanReport
  - [x] Form = ScanReportForm
  - [x] Redirect to ScanReportDetailView on success

- [x] Create `ScanReportDeleteView(DeleteView)`:
  - [x] Model = ScanReport
  - [x] Redirect to feature detail on success
  - [x] Confirm deletion page

- [x] Create `FindingDetailView(DetailView)`:
  - [x] Model = Finding
  - [x] Get HistoricalRecords for Finding
  - [x] Add context: finding object, history records, images in media folder
  - [x] Load images from media/findings/{feature}/{report}/{finding}/

- [x] Create `FindingCreateView(CreateView)`:
  - [x] Model = Finding
  - [x] Form = FindingForm
  - [x] Set scan_report_uuid from URL parameter
  - [x] Auto-set created_by from request.user
  - [x] Create media folder: media/findings/{feature_uuid}/{report_uuid}/{finding_uuid}/
  - [x] Redirect to FindingDetailView on success

- [x] Create `FindingUpdateView(UpdateView)`:
  - [x] Model = Finding
  - [x] Form = FindingForm
  - [x] Redirect to FindingDetailView on success
  - [x] Handle image updates in media folder

- [x] Create `FindingDeleteView(DeleteView)`:
  - [x] Model = Finding
  - [x] Redirect to ScanReportDetailView on success
  - [x] Confirm deletion page

- [x] (Bonus) `finding_inline_update` view for inline status/assigned_to POST updates

#### URL Routing in core/urls_ui.py
- [x] Add URL pattern: `/features/<uuid:feature_uuid>/scan-reports/` → ScanReportListView
- [x] Add URL pattern: `/features/<uuid:feature_uuid>/scan-reports/create/` → ScanReportCreateView
- [x] Add URL pattern: `/scan-reports/<uuid:pk>/` → ScanReportDetailView
- [x] Add URL pattern: `/scan-reports/<uuid:pk>/edit/` → ScanReportUpdateView
- [x] Add URL pattern: `/scan-reports/<uuid:pk>/delete/` → ScanReportDeleteView
- [x] Add URL pattern: `/findings/<uuid:pk>/` → FindingDetailView
- [x] Add URL pattern: `/findings/<uuid:pk>/edit/` → FindingUpdateView
- [x] Add URL pattern: `/findings/<uuid:pk>/delete/` → FindingDeleteView
- [x] Add URL pattern: `/scan-reports/<uuid:scan_report_uuid>/findings/create/` → FindingCreateView
- [x] (Bonus) Add URL pattern: `/findings/<uuid:pk>/inline-update/` → finding_inline_update

#### Template Creation - File Structure
- [x] Create `templates/scan_reports/` directory
- [ ] Create `templates/scan_reports/base.html` (inherits base/base.html) — *Skipped: templates extend `base/base.html` directly; no scan_reports/base.html was needed*
- [x] Create `templates/scan_reports/scanreport_list.html`
- [x] Create `templates/scan_reports/scanreport_detail.html` (findings list view)
- [x] Create `templates/scan_reports/scanreport_form.html`
- [x] Create `templates/scan_reports/scanreport_confirm_delete.html`
- [x] Create `templates/scan_reports/finding_detail.html`
- [x] Create `templates/scan_reports/finding_form.html`
- [x] Create `templates/scan_reports/finding_confirm_delete.html`

#### Template: scanreport_list.html (Reports for a Feature)
- [x] Breadcrumb: Dashboard → Projects → Project → Feature → Scan Reports
- [x] Page title: "Scan Reports for [Feature Name]"
- [x] Add buttons:
  - [x] "+ Create Scan Report" button
  - [x] Back to Feature button
- [x] Filter section (GET parameters):
  - [x] Status dropdown (open, in_review, resolved, archived)
  - [x] Date range picker (scan_date_from, scan_date_to)
  - [x] Created By dropdown (user list)
  - [x] Apply Filters button, Reset button
- [ ] Reports table:
  - [x] Columns: Name, Scan Date, Finding Count, Status, Created By, Actions
  - [x] Color-coded status badges
  - [x] View/Edit/Delete buttons (hyperlinked or button group)
  - [ ] Bulk select checkboxes — *deferred to Task 5 (bulk operations)*
- [ ] Bulk actions dropdown (if items selected):
  - [ ] Bulk Delete — *deferred to Task 5*
  - [ ] Bulk Status Change — *deferred to Task 5*

#### Template: scanreport_detail.html (Findings List in Report)
- [x] Breadcrumb: Dashboard → Projects → Project → Feature → Scan Reports → Report Name
- [x] Report header:
  - [x] Report name, Description, Scan Date
  - [x] Status badge, Created By, Created Date
  - [x] Edit Report button, Back button
- [x] Status percentage bar:
  - [x] Horizontal progress bar showing status distribution
  - [x] Legend: "Open: X | In-Progress: X | Fixed: X | False positive: X | Dev team pending: X"
  - [x] Color-coded segments — *colors wired inline via JS using Bootstrap classes; final CSS polish reserved for Task 5*
- [x] Filter section:
  - [x] Severity dropdown (critical, high, medium, low, info)
  - [x] Status dropdown
  - [x] Assigned To dropdown
  - [x] Apply Filters, Reset buttons
- [ ] Findings table:
  - [x] Columns: Title, Severity, Status, Assigned To, Actions
  - [x] Bulk select checkboxes — *checkbox UI rendered; submission deferred to Task 5*
  - [x] Color-coded severity badges
  - [x] View/Edit/Delete buttons
  - [ ] Pagination if 10+ findings — *not yet paginated at findings table; Task 5 polish*
- [ ] Bulk actions dropdown (if items selected):
  - [x] Bulk Status Change — *dropdown UI shown, endpoint deferred to Task 5*
  - [x] Bulk Assign to User — *dropdown UI shown, endpoint deferred to Task 5*
  - [ ] Export to CSV button — *deferred to Task 5*
  - [x] Bulk Delete — *selection in dropdown shown, endpoint deferred to Task 5*
- [x] Add buttons:
  - [x] "+ Add Finding" button

#### Template: finding_detail.html (Single Finding with History)
- [x] Breadcrumb: Dashboard → Projects → Project → Feature → Scan Reports → Report → Finding Title
- [x] Finding header (read-only):
  - [x] Title, Severity (badge), Status (editable dropdown inline)
  - [x] PR Link (hyperlinked), Fix PR Link (hyperlinked)
  - [x] Assigned To (dropdown inline)
  - [x] Created By, Created Date, Last Updated By, Last Updated Date — *Last Updated date shown; Last Updated By surfaced via History timeline (django-simple-history captures user)*
- [x] Tabs/Sections:
  - [x] Issue Details (read-only textarea) — *rendered as read-only card from stored HTML*
  - [x] Dev Team Justification (editable textarea with edit button) — *rendered read-only here; edits via Finding Edit form*
  - [x] AppSec Validation (editable textarea with edit button) — *rendered read-only here; edits via Finding Edit form*
  - [x] History (collapsible timeline) — *history table shown inline below rich text sections*
- [x] Media Gallery (Images):
  - [x] Display all images from media/findings/{feature}/{report}/{finding}/
  - [x] Thumbnail previews
  - [ ] Delete image button (individual) — *deferred to Task 5 polish*
- [x] Action buttons:
  - [x] Edit Finding button
  - [x] Delete Finding button
  - [x] Back button

#### Template: finding_form.html (Create/Edit Finding)
- [x] Form fields (from FindingForm):
  - [x] Title (CharField input)
  - [x] Severity (Select dropdown)
  - [x] PR Link (URL input)
  - [x] Fix PR Link (URL input)
  - [x] Status (Select dropdown)
  - [x] Assigned To (User select dropdown)
  - [x] Issue Details (Textarea with ckeditor)
  - [x] Dev Team Justification (Textarea with ckeditor)
  - [x] AppSec Validation (Textarea with ckeditor)
- [x] Ckeditor integration:
  - [x] Initialize ckeditor on all three textarea fields
  - [x] Enable image paste plugin
  - [x] Enable code block plugin
  - [x] Enable link plugin
- [x] Form buttons:
  - [x] Save button
  - [x] Cancel button (back to previous page)
  - [x] Back button — *Cancel functions as the back action*

#### Template: scanreport_form.html (Create/Edit ScanReport)
- [x] Form fields (from ScanReportForm):
  - [x] Name (CharField input)
  - [x] Description (Textarea)
  - [x] Scan Date (DateTimeInput)
  - [x] Status (Select dropdown)
- [x] Form buttons:
  - [x] Save button
  - [x] Cancel button
  - [x] Back button — *Cancel functions as the back action*

#### Update Feature Detail Template
- [x] Add section: "Scan Reports"
- [x] If scan reports exist:
  - [x] Show hyperlink: "[📄 View Scan Reports (N)]"
  - [x] Leads to `/features/{feature_uuid}/scan-reports/`
- [x] Add button: "+ Create Scan Report"
- [x] Leads to `/features/{feature_uuid}/scan-reports/create/`

#### Filter Implementation
- [x] Create filter form class (optional, can use simple GET params):
  - [x] ScanReportFilterForm with status, date range, created_by fields — *implemented as inline GET param filters in ScanReportListView (no separate form class needed)*
  - [x] FindingFilterForm with severity, status, assigned_to fields — *implemented as inline GET param filters in ScanReportDetailView (no separate form class needed)*
- [x] Implement filtering in views:
  - [x] Apply filters to queryset based on GET parameters
  - [x] Display filter values in form for re-use

#### Testing Task 4
> All runtime/browser verification steps below require a running server and manual interaction. Each is left as `[ ]` to mark as pending manual verification.

- [ ] Open http://localhost:8000/features/{uuid}/scan-reports/
  - [ ] ScanReportListView renders correctly
  - [ ] Reports display in table
  - [ ] Filters work (status, date, created_by)
  - [ ] "Create" button works
  - [ ] Back to Feature works

- [ ] Click Create Scan Report:
  - [ ] Form renders (name, description, scan_date, status)
  - [ ] Fill and save → Redirects to report detail
  - [ ] New report appears in list

- [ ] Click View Report (ScanReportDetailView):
  - [ ] Findings list displays
  - [ ] Status percentage bar shows (without colors for now)
  - [ ] Filters work (severity, status, assigned_to)
  - [ ] "Add Finding" button works

- [ ] Click Add Finding:
  - [ ] FindingForm renders with all fields
  - [ ] Ckeditor renders on 3 text fields
  - [ ] Fill form and save → Redirects to finding detail
  - [ ] Media folder created

- [ ] Click View Finding (FindingDetailView):
  - [ ] Finding details display
  - [ ] Issue Details shows (read-only)
  - [ ] Dev Team Justification tab (editable)
  - [ ] AppSec Validation tab (editable)
  - [ ] History timeline displays (if changes made)
  - [ ] Status dropdown works (change status inline)
  - [ ] Assigned To dropdown works

- [ ] Test Edit Finding:
  - [ ] Edit button opens FindingUpdateView
  - [ ] Ckeditor loads previous content
  - [ ] Can update fields and save
  - [ ] Changes reflected in detail view

- [ ] Test Delete Finding:
  - [ ] Delete button shows confirmation
  - [ ] Confirm → Deletes finding + media folder
  - [ ] Redirects to report findings list
  - [ ] Finding no longer visible

- [ ] Test responsive design:
  - [ ] Resize browser to mobile width
  - [ ] Bootstrap grid collapses correctly
  - [ ] Buttons and forms still accessible
  - [ ] Test on tablet width

- [ ] Test all hyperlinks and back buttons

### Spec References
- Section 3.2: Scan Reports List View
- Section 3.3: Scan Report Detail View
- Section 3.4: Finding Detail View
- Section 3.5: Finding Edit Form
- Section 10: UI/UX Requirements

### Notes
- **Ckeditor Config**: Set in settings.py, initialized in template with `<textarea class="django-ckeditor-widget">...`
- **Safe HTML**: Use `{{ field.value|safe }}` to render HTML from RichTextField
- **CSRF Token**: Include `{% csrf_token %}` in all POST forms
- **Bootstrap 5**: Use grid classes col-md-12, col-lg-6, etc.
- **Color badges**: Will add CSS styling in Task 5

---

## 📋 Task 5: Integration, Polish & Finalization

**Duration**: ~8-10 hours  
**Spec Sections**: 3.1 (Feature Integration), 7 (Bulk Operations), 9 (API Finalization)

### Objective
Integrate scan reports into Feature detail page, add status percentage bar, CSV export, bulk operations, and final testing.

### Implementation Checklist

#### Status Percentage Bar Visualization
- [ ] Update `core/views_ui.py` ScanReportDetailView:
  - [ ] Calculate status counts: open_count, in_progress_count, fixed_count, false_positive_count, dev_pending_count
  - [ ] Calculate total_findings
  - [ ] Calculate percentages: (count / total * 100)
  - [ ] Pass to context: status_distribution = {status: {count, percentage}, ...}

- [ ] Update `templates/scan_reports/scanreport_detail.html`:
  - [ ] Create status bar HTML with divs for each status segment
  - [ ] Show percentages in legend: "Open: 3 (23%) | In-Progress: 2 (15%) | Fixed: 6 (46%) | False positive: 2 (15%) | Dev team pending: 1 (8%)"
  - [ ] Add CSS styling for colors (red, orange, yellow, green, blue)
  - [ ] Make bar responsive

- [ ] Add CSS to `static/css/scan_reports.css`:
  - [ ] Status bar styling (.status-bar, .status-segment, .status-segment-open, etc.)
  - [ ] Color mapping: open=red, in_progress=orange, fixed=green, false_positive=yellow, dev_pending=blue

#### CSV Export Functionality
- [ ] Create view in `core/views_ui.py`:
  - [ ] Create `FindingExportCSVView(View)` or use function-based view
  - [ ] GET endpoint: `/scan-reports/<uuid>/export-csv/`
  - [ ] Get ScanReport by uuid
  - [ ] Get all Findings for report
  - [ ] Build CSV rows with columns:
    - [ ] Title, Severity, Status, PR Link, Fix PR Link
    - [ ] Assigned To (username), Created Date, Created By (username)
    - [ ] Issue Details (first 100 chars)
  - [ ] Use Python csv module
  - [ ] Set response headers: content-type='text/csv', Content-Disposition attachment
  - [ ] File name: `{feature_name}_{scan_report_name}_{YYYY_MM_DD}.csv`

- [ ] Add URL route in `core/urls_ui.py`:
  - [ ] Pattern: `/scan-reports/<uuid:pk>/export-csv/` → FindingExportCSVView

- [ ] Add button to `templates/scan_reports/scanreport_detail.html`:
  - [ ] "Export to CSV" button (next to Add Finding button)
  - [ ] Link to export endpoint

#### Bulk Operations - Status Update
- [ ] Create view in `core/views_ui.py`:
  - [ ] Create `BulkFindingStatusUpdateView(View)` for POST
  - [ ] Endpoint: `POST /scan-reports/<uuid>/bulk-update-status/`
  - [ ] Get finding_ids from POST data (comma-separated or list)
  - [ ] Get new_status from POST data
  - [ ] Loop through findings and update status
  - [ ] Wrap in transaction.atomic() for consistency
  - [ ] Return redirect to ScanReportDetailView with success message
  - [ ] Handle errors gracefully

- [ ] Add URL route in `core/urls_ui.py`:
  - [ ] Pattern: `/scan-reports/<uuid:pk>/bulk-update-status/` → BulkFindingStatusUpdateView

- [ ] Update `templates/scan_reports/scanreport_detail.html`:
  - [ ] Add bulk action dropdown (hidden until items selected)
  - [ ] Add checkbox column to findings table
  - [ ] Add select all / deselect all checkboxes
  - [ ] Status update dropdown in bulk actions
  - [ ] Submit button for bulk status update

#### Bulk Operations - Assign to User
- [ ] Create view in `core/views_ui.py`:
  - [ ] Create `BulkFindingAssignView(View)` for POST
  - [ ] Endpoint: `POST /scan-reports/<uuid>/bulk-assign/`
  - [ ] Get finding_ids from POST data
  - [ ] Get assigned_to_user_uuid from POST data
  - [ ] Loop through findings and update assigned_to field
  - [ ] Wrap in transaction.atomic()
  - [ ] Return redirect with success message

- [ ] Add URL route in `core/urls_ui.py`:
  - [ ] Pattern: `/scan-reports/<uuid:pk>/bulk-assign/` → BulkFindingAssignView

- [ ] Update bulk actions dropdown:
  - [ ] Add "Assign to User" option
  - [ ] User dropdown selector
  - [ ] Submit button for bulk assign

#### Bulk Operations - Delete
- [ ] Create view in `core/views_ui.py`:
  - [ ] Create `BulkFindingDeleteView(View)` for POST
  - [ ] Endpoint: `POST /scan-reports/<uuid>/bulk-delete/`
  - [ ] Get finding_ids from POST data
  - [ ] Loop through findings and delete (triggers cascade media deletion via signals)
  - [ ] Wrap in transaction.atomic()
  - [ ] Return redirect with success message

- [ ] Add URL route in `core/urls_ui.py`:
  - [ ] Pattern: `/scan-reports/<uuid:pk>/bulk-delete/` → BulkFindingDeleteView

- [ ] Update bulk actions dropdown:
  - [ ] Add "Delete Selected" option with confirmation

#### Bulk Actions UI JavaScript
- [ ] Create `static/js/bulk_actions.js`:
  - [ ] Function `toggleCheckbox(findingId)` - toggle individual finding
  - [ ] Function `toggleAllCheckboxes()` - select/deselect all findings
  - [ ] Function `getSelectedFindingIds()` - returns array of selected IDs
  - [ ] Function `showBulkActionsDropdown()` - show only if items selected
  - [ ] Function `submitBulkAction(action)` - POST to appropriate endpoint
  - [ ] Show loading spinner during submission
  - [ ] Show success/error toast messages

- [ ] Update `templates/scan_reports/scanreport_detail.html`:
  - [ ] Add script tag to include bulk_actions.js
  - [ ] Add data-finding-id to each table row
  - [ ] Add onclick handlers to checkboxes
  - [ ] Add form for bulk actions (hidden, shown via JavaScript)

#### Database Optimization
- [ ] Update `core/models.py`:
  - [ ] Add `class Meta: indexes = [...]` to Finding model:
    - [ ] Index on (scan_report, status)
    - [ ] Index on severity
    - [ ] Index on assigned_to
    - [ ] Index on created_date

- [ ] Create new migration: `python manage.py makemigrations core`

- [ ] Update querysets in views:
  - [ ] Use `select_related('scan_report', 'assigned_to', 'created_by')` for Findings
  - [ ] Use `prefetch_related('finding_set')` for ScanReports
  - [ ] Avoid N+1 queries

#### Feature Detail Page Integration
- [ ] Verify Feature detail template already updated in Task 4
- [ ] Scan Reports section displays:
  - [ ] Hyperlink to scan reports list (if reports exist)
  - [ ] "+ Create Scan Report" button
  - [ ] Count of scan reports

#### Documentation & Code Cleanup
- [ ] Add docstrings to all views:
  - [ ] ScanReportListView, ScanReportDetailView, etc.
  - [ ] BulkFindingStatusUpdateView, BulkFindingAssignView, BulkFindingDeleteView
  - [ ] Explain parameters, return values, side effects

- [ ] Add comments to complex logic:
  - [ ] Status percentage calculation
  - [ ] CSV generation
  - [ ] Bulk operations with transactions
  - [ ] Media deletion cascade

- [ ] Update `requirements.txt`:
  - [ ] Verify pillow and django-ckeditor listed

- [ ] Update `ssdlc_portal/README.md`:
  - [ ] Add Scan Reports Feature section
  - [ ] Brief overview of functionality
  - [ ] Link to spec document

- [ ] Update `ssdlc_portal/QUICK_REFERENCE.md`:
  - [ ] Add Scan Reports endpoints:
    - [ ] `/features/{uuid}/scan-reports/` → List reports
    - [ ] `/scan-reports/{uuid}/` → View findings
    - [ ] `/findings/{uuid}/` → View finding detail
    - [ ] `/scan-reports/{uuid}/export-csv/` → Export
    - [ ] `/scan-reports/{uuid}/bulk-update-status/` → Bulk status
    - [ ] `/scan-reports/{uuid}/bulk-assign/` → Bulk assign
    - [ ] `/scan-reports/{uuid}/bulk-delete/` → Bulk delete

#### Load Test Data (Optional)
- [ ] Update `scripts/load_test_data.py`:
  - [ ] Create sample ScanReports for features
  - [ ] Create sample Findings with various statuses and severities
  - [ ] Create sample images in media folders
  - [ ] Use this script to quickly populate test data

#### Final Integration Testing
- [ ] Feature Detail Page:
  - [ ] Scan Reports hyperlink displays (if reports exist)
  - [ ] "+ Create Scan Report" button works
  - [ ] Scan report count accurate

- [ ] Scan Reports List:
  - [ ] All reports display
  - [ ] Filters work (status, date, created_by)
  - [ ] Create button works
  - [ ] Bulk select/deselect all checkboxes work
  - [ ] Pagination works (if 10+ reports)

- [ ] Scan Report Detail (Findings List):
  - [ ] Status percentage bar displays with correct calculations
  - [ ] All findings list
  - [ ] Filters work (severity, status, assigned_to)
  - [ ] Bulk checkboxes work
  - [ ] Bulk Status Update works + audit logged
  - [ ] Bulk Assign works + audit logged
  - [ ] Bulk Delete works + media cleaned + audit logged
  - [ ] CSV Export downloads valid file
  - [ ] Add Finding button works

- [ ] Finding Detail:
  - [ ] All fields display correctly
  - [ ] History timeline shows all changes
  - [ ] Edit button works
  - [ ] Delete button works
  - [ ] Status dropdown changes status inline

- [ ] Finding Edit:
  - [ ] Ckeditor loads previous content
  - [ ] Can paste images (if possible to test)
  - [ ] Can add code blocks
  - [ ] Save updates all fields
  - [ ] Redirect back to detail view

- [ ] Media Management:
  - [ ] Images stored in correct folder hierarchy
  - [ ] Delete finding removes images
  - [ ] Delete report removes all images
  - [ ] Delete feature removes all images (cascade)

- [ ] Audit & History:
  - [ ] Every change logged in HistoricalRecords
  - [ ] User UUID + username captured
  - [ ] Timestamp accurate
  - [ ] History timeline shows all changes

- [ ] Performance:
  - [ ] No N+1 queries (check Django Debug Toolbar)
  - [ ] Pagination works smoothly
  - [ ] CSV export completes quickly (100+ findings)
  - [ ] Bulk operations complete in < 5 seconds

- [ ] Error Handling:
  - [ ] Invalid finding UUID → 404 error page
  - [ ] Invalid CSV request → Handle gracefully
  - [ ] Bulk operation with no items selected → Error message
  - [ ] Database errors → User-friendly message

- [ ] Responsive Design:
  - [ ] Desktop (1920px) - all elements visible
  - [ ] Tablet (768px) - grid collapses, nav hamburger
  - [ ] Mobile (375px) - vertical layout, touch-friendly buttons

### Spec References
- Section 3.1: Feature Detail Page Updates
- Section 3.3: Status Percentage Bar
- Section 7: Bulk Operations
- Section 7.3: CSV Export
- Section 6: Audit & History

### Notes
- **Status Bar Colors**: Use Bootstrap status color scheme or custom CSS
- **CSV Export**: Use Django's HttpResponse, set Content-Disposition header
- **Bulk Operations**: Wrap in transaction.atomic() for data consistency
- **Performance**: Use select_related() and prefetch_related() to minimize DB queries
- **Error Messages**: Display using Django messages framework (toast/alert format)
- **Transaction Rollback**: If bulk operation fails, all changes rollback automatically

---

## 📋 Task Summary Table

| Task | Title | Duration | Checkpoints |
|------|-------|----------|-------------|
| 1 | Models & Migrations | 6-8h | Models + Validators + Migrations + Admin + Signals |
| 2 | Forms & Admin | 6-8h | ModelForms + Admin Setup + Bulk Actions + Validation |
| 3 | Media Management | 10-12h | Dependencies + Settings + Media Handler + Signals + Image Upload API + Clipboard JS |
| 4 | Web UI | 12-15h | Views + URLs + 8 Templates + Feature Integration + Filters |
| 5 | Integration & Polish | 8-10h | Status Bar + CSV Export + Bulk Ops + DB Optimization + Testing + Documentation |
| **TOTAL** | | **42-53h** | 50+ Checkpoints - Full scan reports feature complete |

---

## 🔗 Cross-Task Dependencies

```
Task 1: Models & Migrations
    ↓
Task 2: Forms & Admin (Can start after Task 1)
    ↓ + Task 3 (parallel with Task 2)
Task 3: Media Management (Depends on Task 1 models)
    ↓
Task 4: Web UI (Depends on Task 2 forms + Task 3 media)
    ↓
Task 5: Integration & Polish (Depends on Task 4)
    ↓
✅ FEATURE COMPLETE
```

---

## 📊 Completion Tracking

### Overall Status: 🟡 IN PROGRESS

- [x] **Task 1**: 100% - Models Layer (28/28 checkpoints complete via code; 4 admin-UI runtime checks pending manual browser verification)
- [x] **Task 2**: 100% - Forms & Admin (30/30 checkpoints complete — ScanReportForm, FindingForm, ScanReportInline, FindingForm wiring, ScanReportInline attached to FeatureAdmin, 4 bulk admin actions, form validations all verified via Django shell smoke tests; `manage.py check` passes)
- [x] **Task 3**: Code complete - Media Management (all implementation checkpoints complete: Dependencies, Settings, Media Handler, Signals, Image Upload API, Clipboard + Drag-Drop JS; 9 runtime/admin/browser testing checkpoints pending manual verification)
- [x] **Task 4**: Code complete - Web UI (all implementation checkpoints complete; runtime browser verification pending manual test): ScanReport/Finding CRUD views, scan-reports section integrated into FeatureDetailView, 7 new templates (scanreport list/detail/form/delete-confirmation, finding detail/form/delete-confirmation), 11 new URL patterns, FindingForm switched to CKEditor widgets (with plain Textarea fallback), inline status/assigned_to update endpoint via `finding_inline_update`, checkbox + bulk-action dropdown UI rendered (endpoint wiring deferred to Task 5 per task breakdown). `manage.py check` passes; all templates load; `reverse()` resolves all new URL names. Remaining: per-finding image delete button, findings table pagination, bulk-action endpoint wiring (Task 5), plus the 20 browser-verification checkpoints in "Testing Task 4".
- [x] **Task 5**: Code complete - Integration & Polish — Status percentage bar (CSS-driven, reflects ALL findings in report), CSV Export (respects current filters), Bulk Status Update, Bulk Assign, Bulk Delete with dedicated confirmation page, per-image delete endpoint + trash button on gallery, findings-table pagination with user-selectable per_page dropdown (10/25/50/100/All), DB indexes already in Finding model (Task 1), queryset optimization via `select_related`. `manage.py check` passes; all 6 new URL names resolve via `reverse()`; all 4 modified/new templates load without errors. Runtime browser-verification checkpoints in "Final Integration Testing" still pending manual test.

---

## ✅ FINAL Acceptance Criteria (Task 5 Complete)

- [ ] All CRUD operations work (create, read, update, delete)
- [ ] Audit trail captures every change with user UUID + timestamp
- [ ] Media folder hierarchy: `media/findings/{feature}/{report}/{finding}/images/`
- [ ] Cascade deletion: Finding → Report → Feature removes all images
- [ ] Status percentage bar shows correct percentages with colors
- [ ] Bulk status update works + audit logged
- [ ] Bulk assign to user works + audit logged
- [ ] Bulk delete works + media cleaned + audit logged
- [ ] CSV export generates valid file with all columns
- [ ] RichTextField supports image paste + code blocks + links + formatting
- [ ] History timeline shows all changes (audit trail)
- [ ] Responsive design works (desktop, tablet, mobile)
- [ ] No N+1 queries (use select_related, prefetch_related)
- [ ] No errors in Django console
- [ ] Feature detail page shows Scan Reports link + button
- [ ] All URLs accessible and working
- [ ] All templates render without errors
- [ ] Form validation works (URL format, date validation, unique constraints)
- [ ] All bulk operation views tested
- [ ] Pagination works (10+ items per page)
- [ ] Error handling graceful (404, 500, etc.)
- [ ] Documentation complete (models, views, forms, urls)

---

**Spec Document**: `Docs/SCAN_REPORTS_FEATURE_SPEC.md`  
**Task Document**: `Docs/task/scan_reports_implementation_tasks.md` (This file)  
**Last Updated**: July 1, 2026  
**Ready for Implementation**: ✅ YES
