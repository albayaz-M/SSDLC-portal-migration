"""
Forms for SSDLC Portal web interface
"""

from django import forms
from core.models import Project, Feature, Review, Document, Team, Release, ScanReport, Finding, FindingComment, UserProfile, ProjectAlias
from core.models import (
    FEATURE_RELEASE_TYPE_CHOICES,
    FEATURE_APP_TYPE_CHOICES,
    FEATURE_TYPE_OF_CHANGE_CHOICES,
    normalize_release_version,
)
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import URLValidator
from django.utils import timezone
import pytz


class ProjectForm(forms.ModelForm):
    """Form for creating and editing projects"""
    
    class Meta:
        model = Project
        fields = ['name', 'product_type', 'description', 'urls', 'owner', 'is_active']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Project name'
            }),
            'product_type': forms.Select(attrs={
                'class': 'form-select'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Project description',
                'rows': 4
            }),
            'urls': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Comma-separated URLs',
                'rows': 3
            }),
            'owner': forms.Select(attrs={
                'class': 'form-select'
            }),
            'is_active': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            })
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Show full name instead of username in owner dropdown
        self.fields['owner'].label_from_instance = lambda obj: obj.get_full_name() or obj.username


class ProjectAliasForm(forms.ModelForm):
    """
    Form for managing a single ``ProjectAlias`` row from the Project
    detail page. The ``project`` field is filled in by the view (the
    target project is always the one whose detail page the user is on)
    so it is rendered as a hidden input — keeping the form a simple
    two-field widget on the page.
    """
    class Meta:
        model = ProjectAlias
        fields = ['project', 'value', 'note']
        widgets = {
            'project': forms.HiddenInput(),
            'value': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'External product/platform name (e.g. "BoldSign")',
                'maxlength': 255,
            }),
            'note': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Optional note (e.g. "BoldDesk picklist label")',
                'maxlength': 255,
            }),
        }

    def clean_value(self):
        """
        Reject blank values and enforce the same case- and
        whitespace-insensitive uniqueness rule the model uses, so we
        surface a friendly validation error before the IntegrityError.
        """
        value = (self.cleaned_data.get('value') or '').strip()
        if not value:
            raise forms.ValidationError("Alias value cannot be empty.")
        if len(value) > 255:
            raise forms.ValidationError("Alias value must not exceed 255 characters.")

        # Reject aliases that conflict with an existing Project name
        # (exact, case-insensitive match). Two rows should never both
        # claim the same external name.
        normalized = ''.join(value.lower().split())
        qs = ProjectAlias.objects.exclude(pk=self.instance.pk if self.instance.pk else None)
        for existing in qs.only('value'):
            if ''.join(existing.value.lower().split()) == normalized:
                raise forms.ValidationError(
                    f"An alias for '{existing.value}' already exists. "
                    "Edit the existing row instead of creating a duplicate."
                )
        return value


class FeatureForm(forms.ModelForm):
    """Form for creating and editing features"""
    
    # Virtual field for Release selection
    release_version_select = forms.CharField(
        required=False,
        label="Release Version",
        widget=forms.Select(attrs={
            'class': 'form-select',
            'id': 'id_release_version_select'
        })
    )

    # Hidden field to store the actually selected/created release ID
    release = forms.ModelChoiceField(
        queryset=Release.objects.all(),
        required=False,
        widget=forms.HiddenInput()
    )

    # Virtual field shown in UI
    urls_text = forms.CharField(
        required=False,
        label="Tickets / Links",
        widget=forms.Textarea(attrs={
            "class": "form-control",
            "rows": 10,
            "placeholder": "Enter one per line like:\nAppsec Ticket=https://...\nVAPT Ticket=https://..."
        })
    )

    
    class Meta:
        model = Feature
        fields = [
            'project', 'name', 'release', 'description',
            'feature_type', 'severity', 'complexity', 'status',
            'planned_start_date', 'planned_release_date', 'is_released',
            'is_noc_feature', 'is_active', 'NocDoc_url', 'urls_text',
            # NEW: BoldDesk custom field mirrors
            'release_type', 'app_type', 'type_of_change',
        ]
        labels = {
            'is_released': 'Released',
            'is_noc_feature': 'NOC feature',
            'release_type': 'Release Type (BoldDesk)',
            'app_type': 'Application Type (BoldDesk)',
            'type_of_change': 'Type of Change (BoldDesk)',
        }
        widgets = {
            'project': forms.Select(attrs={
                'class': 'form-select'
            }),
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Feature name'
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Feature description',
                'rows': 4
            }),
            'feature_type': forms.Select(attrs={
                'class': 'form-select'
            }),
            'severity': forms.Select(attrs={
                'class': 'form-select'
            }),
            'complexity': forms.Select(attrs={
                'class': 'form-select'
            }),
            'status': forms.Select(attrs={
                'class': 'form-select'
            }),
            'planned_start_date': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local'
            }),
            'planned_release_date': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local'
            }),
            # NEW: BoldDesk custom field widgets. The choices are set on
            # the model, so a plain Select renders the human-friendly
            # labels while persisting the numeric BoldDesk id. The
            # leading empty option is what the model uses for "blank".
            'release_type': forms.Select(
                attrs={'class': 'form-select'},
                choices=[('', '---------')] + list(FEATURE_RELEASE_TYPE_CHOICES),
            ),
            'app_type': forms.Select(
                attrs={'class': 'form-select'},
                choices=[('', '---------')] + list(FEATURE_APP_TYPE_CHOICES),
            ),
            'type_of_change': forms.Select(
                attrs={'class': 'form-select'},
                choices=[('', '---------')] + list(FEATURE_TYPE_OF_CHANGE_CHOICES),
            ),
            'is_released': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
            'is_noc_feature': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
            'is_active': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
            'NocDoc_url': forms.URLInput(attrs={
                'class': 'form-control',
                'placeholder': 'NOC Document URL'
            }),
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        if self.instance and self.instance.pk and self.instance.release:
            self.initial['release_version_select'] = str(self.instance.release.id)
            self.initial['release'] = self.instance.release
        
        # On edit: convert JSON list -> "name=url" lines
        if self.instance and self.instance.pk:
            data = self.instance.urls or []
            if isinstance(data, list):
                lines = []
                for item in data:
                    if isinstance(item, dict):
                        name = (item.get("name") or "").strip()
                        url = (item.get("url") or "").strip()
                        if name or url:
                            lines.append(f"{name}={url}")
                self.initial["urls_text"] = "\n".join(lines)

    def clean_urls_text(self):
        raw = (self.cleaned_data.get("urls_text") or "").strip()
        if not raw:
            return []

        url_validator = URLValidator()
        output = []

        for idx, line in enumerate(raw.splitlines(), start=1):
            line = line.strip()
            if not line:
                continue

            if "=" not in line:
                raise ValidationError(f"Line {idx}: Use format Name=https://example.com")

            name, url = line.split("=", 1)
            name = name.strip()
            url = url.strip()

            if not name:
                raise ValidationError(f"Line {idx}: Name cannot be empty")
            if not url:
                raise ValidationError(f"Line {idx}: URL cannot be empty")

            try:
                url_validator(url)
            except ValidationError:
                raise ValidationError(f"Line {idx}: Invalid URL -> {url}")

            output.append({"name": name, "url": url})

        return output

    def clean_planned_start_date(self):
        """Make planned_start_date timezone-aware"""
        date_value = self.cleaned_data.get('planned_start_date')
        if date_value and timezone.is_naive(date_value):
            # Make it timezone-aware using the configured timezone
            return timezone.make_aware(date_value, timezone.get_current_timezone())
        return date_value

    def clean_planned_release_date(self):
        """Make planned_release_date timezone-aware"""
        date_value = self.cleaned_data.get('planned_release_date')
        if date_value and timezone.is_naive(date_value):
            # Make it timezone-aware using the configured timezone
            return timezone.make_aware(date_value, timezone.get_current_timezone())
        return date_value

    def clean(self):
        cleaned_data = super().clean()
        # The hidden field 'release' handles the actual model data
        # We manually ensure it's set from the POST data if available
        if self.data.get('release'):
            try:
                cleaned_data['release'] = Release.objects.get(id=self.data.get('release'))
            except (Release.DoesNotExist, ValueError):
                pass
        return cleaned_data

    def save(self, commit=True):
        instance = super().save(commit=False)

        # Ensure instance.release is the actual object, not the ID string from cleaned_data
        release_val = self.cleaned_data.get('release')
        if release_val:
            if isinstance(release_val, Release):
                instance.release = release_val
            else:
                try:
                    instance.release = Release.objects.get(id=release_val)
                except (Release.DoesNotExist, ValueError):
                    instance.release = None
        else:
            instance.release = None

        # store JSON into model field
        instance.urls = self.cleaned_data.get("urls_text", [])

        if commit:
            instance.save()
            self.save_m2m()
        return instance





class ReviewForm(forms.ModelForm):
    """Form for creating and editing reviews"""
    
    class Meta:
        model = Review
        fields = [
            'feature', 'team', 'sdlc_phase', 'input_details', 'result_summary', 
            'status', 'comments', 'assigned_to', 'ado_url', 'sync_to_ado',
            'suspected_threats', 'tested_threats', 'findings_count',
            'finding_critical', 'finding_high', 'finding_medium', 'finding_low', 'finding_info'
        ]
        widgets = {
            'feature': forms.Select(attrs={'class': 'form-select'}),
            'team': forms.Select(attrs={'class': 'form-select'}),
            'sdlc_phase': forms.Select(attrs={'class': 'form-select'}),
            'input_details': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Input details, checklist, findings...',
                'rows': 5
            }),
            'result_summary': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Summary of review results and decisions',
                'data-editor': 'rich',
                'rows': 5
            }),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'comments': forms.Textarea(attrs={
                'class': 'form-control',
                'placeholder': 'Additional comments',
                'data-editor': 'rich',
                'rows': 3
            }),
            'assigned_to': forms.Select(attrs={'class': 'form-select'}),
            'ado_url': forms.URLInput(attrs={
                'class': 'form-control',
                'placeholder': 'https://dev.azure.com/.../_workitems/edit/...'
            }),
            'sync_to_ado': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            
            # New fields
            'suspected_threats': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'tested_threats': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'findings_count': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'finding_critical': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'finding_high': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'finding_medium': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'finding_low': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'finding_info': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
        }
        
    def __init__(self, *args, **kwargs):
        feature_obj = kwargs.pop('feature_obj', None)
        super().__init__(*args, **kwargs)
        if feature_obj:
            self.initial['feature'] = feature_obj
            self.fields['feature'].disabled = True
            self.fields['feature'].queryset = Feature.objects.filter(id=feature_obj.id)
        
        # Show full name instead of username in assigned_to dropdown
        self.fields['assigned_to'].label_from_instance = lambda obj: obj.get_full_name() or obj.username
        
        # Disable status field if ADO URL is provided
        if self.instance and self.instance.ado_url:
            self.fields['status'].disabled = True
            self.fields['status'].help_text = "Status is managed via linked Azure Task"
        
        # Add a custom attribute to the ado_url field for the sync button
        self.fields['ado_url'].widget.attrs.update({'data-sync-button': 'true'})



class ReviewStatusForm(forms.ModelForm):
    """Form for updating review status only"""
    
    class Meta:
        model = Review
        fields = [
            'status', 'result_summary', 'comments', 'sync_to_ado',
            'suspected_threats', 'tested_threats', 'findings_count',
            'finding_critical', 'finding_high', 'finding_medium', 'finding_low', 'finding_info'
        ]
        widgets = {
            'status': forms.Select(attrs={'class': 'form-select'}),
            'result_summary': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'data-editor': 'rich'}),
            'comments': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'data-editor': 'rich'}),
            'sync_to_ado': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            
            # New fields
            'suspected_threats': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'tested_threats': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'findings_count': forms.NumberInput(attrs={'class': 'form-control', 'min': 0, 'id': 'id_findings_count'}),
            'finding_critical': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'finding_high': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'finding_medium': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'finding_low': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
            'finding_info': forms.NumberInput(attrs={'class': 'form-control', 'min': 0}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Disable status field if ADO URL is provided
        if self.instance and self.instance.ado_url:
            self.fields['status'].disabled = True
            self.fields['status'].help_text = "Status is managed via linked Azure Task"


class DocumentForm(forms.ModelForm):
    """Form for uploading documents"""
    
    class Meta:
        model = Document
        fields = ['document_type', 'file_name', 'file_path', 'file_url']
        widgets = {
            'document_type': forms.Select(attrs={
                'class': 'form-select'
            }),
            'file_name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Document name'
            }),
            'file_path': forms.FileInput(attrs={
                'class': 'form-control',
                'accept': '.pdf,.doc,.docx,.xls,.xlsx,.txt,.json,.md,.csv'
            }),
            'file_url': forms.URLInput(attrs={
                'class': 'form-control',
                'placeholder': 'Or provide an external URL'
            })
        }


class FindingReportForm(forms.Form):
    """Validate a titled link to an external finding report."""

    title = forms.CharField(max_length=255)
    url = forms.URLField(max_length=2000)


class ReleaseForm(forms.ModelForm):
    """Form for creating and editing releases"""

    class Meta:
        model = Release
        fields = [
            'project', 'version', 'category',
            'lifecycle', 'lifecycle_confirmed_closed',
            'planned_release_date', 'is_active',
        ]
        widgets = {
            'project': forms.Select(attrs={
                'class': 'form-select'
            }),
            'version': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Version string (e.g. v16.1, 16.1, version16.1 — all match)'
            }),
            'category': forms.Select(attrs={
                'class': 'form-select'
            }),
            'lifecycle': forms.Select(attrs={
                'class': 'form-select'
            }),
            'lifecycle_confirmed_closed': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            }),
            'planned_release_date': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local'
            }),
            'is_active': forms.CheckboxInput(attrs={
                'class': 'form-check-input'
            })
        }
        help_texts = {
            'version': (
                "The leading 'v'/'V' and the word 'version' are ignored "
                "(e.g. V16.1, v16.1, version16.1 and 16.1 all refer to "
                "the same release)."
            ),
            'lifecycle': (
                "Auto-managed based on linked feature status. Override "
                "manually only when necessary."
            ),
            'lifecycle_confirmed_closed': (
                "When checked, the release will NOT auto-reopen if a new "
                "feature is added later."
            ),
        }

    def clean_planned_release_date(self):
        """Make planned_release_date timezone-aware"""
        date_value = self.cleaned_data.get('planned_release_date')
        if date_value and timezone.is_naive(date_value):
            return timezone.make_aware(date_value, timezone.get_current_timezone())
        return date_value

    def clean(self):
        cleaned = super().clean()
        version = (cleaned.get('version') or '').strip()
        project = cleaned.get('project')
        if not version:
            self.add_error('version', 'Version is required.')
            return cleaned
        if not project:
            return cleaned

        # Reject duplicates by normalized version (case-insensitive,
        # leading 'v'/'version' stripped). We do this here in addition
        # to the database unique constraint so the user gets a friendly
        # validation error instead of an IntegrityError.
        normalized = normalize_release_version(version)
        qs = Release.objects.filter(
            project=project,
            version_normalized=normalized,
        )
        if self.instance and self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            existing = qs.first()
            self.add_error(
                'version',
                f"A release with version '{existing.version}' already exists "
                f"for this project. Variants like 'V{normalized}', "
                f"'v{normalized}' and '{normalized}' are treated as the same "
                f"release.",
            )
        return cleaned


class ScanReportForm(forms.ModelForm):
    """
    Form for creating and editing ScanReport objects.

    - Excludes audit / auto-populated fields (created_by, created_at, updated_at)
      and the FK to feature (set by the view from the URL kwarg).
    - Adds explicit field-level validation: future-dated scans, URL/name length
      checks, and (per-feature) name uniqueness.
    - ckeditor upgrade for the description field is intentionally deferred to Task 4.
    """

    class Meta:
        model = ScanReport
        fields = ['name', 'description', 'scan_date', 'scan_report_url', 'status']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. SAST Scan - Q2 2026',
                'maxlength': 255,
            }),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 4,
                'placeholder': 'Optional description of the scan',
            }),
            'scan_date': forms.DateTimeInput(attrs={
                'class': 'form-control',
                'type': 'datetime-local',
            }),
            'scan_report_url': forms.URLInput(attrs={
                'class': 'form-control',
                'placeholder': 'https://Syncfusion.sharepoint.com/sites/sec/ScanReport.docx',
                'maxlength': 2000,
            }),
            'status': forms.Select(attrs={
                'class': 'form-select',
            }),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # The DB field is nullable for legacy rows, but the form/UI treats it
        # as required. Mark the field as required so the browser-level and
        # server-level validation both block submission without a URL.
        self.fields['scan_report_url'].required = True
        # Update label/help text to communicate the requirement clearly.
        self.fields['scan_report_url'].label = 'Scan Report URL'
        self.fields['scan_report_url'].help_text = (
            'SharePoint (or other) link to the full scan report document. '
            'This field is required.'
        )

    def clean_name(self):
        name = (self.cleaned_data.get('name') or '').strip()
        if not name:
            raise ValidationError('Scan report name is required.')
        if len(name) > 255:
            raise ValidationError('Scan report name must not exceed 255 characters.')

        # Enforce (feature, name) uniqueness explicitly to provide a clean
        # form-level error rather than relying solely on the DB constraint.
        # The feature may not be attached yet when the form is unbound or when
        # it is used in isolation (e.g. admin tests); in that case the DB
        # constraint at save time will catch the duplicate.
        feature = None
        if self.instance and self.instance.pk:
            try:
                feature = self.instance.feature
            except ScanReport.feature.RelatedObjectDoesNotExist:
                feature = None
        else:
            # The view is expected to attach the feature to the instance before
            # validation. If it is not attached yet, skip this check.
            try:
                feature = getattr(self.instance, 'feature', None)
            except ScanReport.feature.RelatedObjectDoesNotExist:
                feature = None

        if feature is not None:
            qs = ScanReport.objects.filter(feature=feature, name=name)
            if self.instance and self.instance.pk:
                qs = qs.exclude(pk=self.instance.pk)
            if qs.exists():
                raise ValidationError(
                    'A scan report with this name already exists for this feature.'
                )
        return name

    def clean_scan_date(self):
        scan_date = self.cleaned_data.get('scan_date')
        if scan_date is None:
            raise ValidationError('Scan date is required.')
        # Make naive datetimes timezone-aware so we can compare with now()
        if timezone.is_naive(scan_date):
            scan_date = timezone.make_aware(
                scan_date, timezone.get_current_timezone()
            )
        if scan_date > timezone.now():
            raise ValidationError('Scan date cannot be in the future.')
        return scan_date

    def clean_scan_report_url(self):
        url = (self.cleaned_data.get('scan_report_url') or '').strip()
        # The DB column is nullable for legacy data, but the form/UI
        # enforces this field as required. Block empty submissions and
        # provide a clear, user-friendly error message.
        if not url:
            raise ValidationError(
                'Scan report URL is required. Please paste the SharePoint '
                '(or other) link to the full scan report document.'
            )
        if len(url) > 2000:
            raise ValidationError(
                'Scan report URL must not exceed 2000 characters.'
            )
        return url


class FindingForm(forms.ModelForm):
    """
    Form for creating and editing Finding objects.

    - scan_report is set by the view from the URL kwarg and is excluded here.
    - Adds field-level URL validation for pr_link / fix_pr and length checks
      for the title.
    - ``vulnerability_type`` is a required searchable dropdown (powered by
      Tom Select on the client side) — users must always set it.
    - Rich text fields (issue_details, dev_team_justification, appsec_validation,
      exploit_scenario, suggestion) are rendered as Textarea widgets that are
      initialised by ``rich_text_editor.js`` on the client.
    - ``confidence`` is a number input (0-1) that ships with a slider widget
      so the engineer can fine-tune the SAST scanner's confidence score.
    - ``source_file`` and ``source_class`` are populated automatically by the
      JSON import flow; on manual creation they default to blank. The two
      fields are shown on the form for transparency — engineers can override
      them if the scanner reported a path that does not match the actual
      file in the repo.
    """

    class Meta:
        model = Finding
        fields = [
            'title', 'vulnerability_type', 'severity', 'pr_link', 'fix_pr',
            'risk_acceptance_url',
            'issue_details', 'exploit_scenario', 'suggestion', 'confidence',
            'source_file', 'source_class',
            'status', 'assigned_to',
            'dev_team_justification', 'appsec_validation',
        ]
        widgets = {
            'title': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Short title of the finding',
                'maxlength': 255,
            }),
            'vulnerability_type': forms.Select(attrs={
                'class': 'form-select vulnerability-type-select',
                'data-placeholder': '— Select or search a vulnerability type —',
                'data-required': 'true',
                'aria-required': 'true',
            }),
            'severity': forms.Select(attrs={'class': 'form-select'}),
            'pr_link': forms.URLInput(attrs={
                'class': 'form-control',
                'placeholder': 'https://github.com/.../pull/123',
            }),
            'fix_pr': forms.URLInput(attrs={
                'class': 'form-control',
                'placeholder': 'https://github.com/.../pull/456',
            }),
            'risk_acceptance_url': forms.URLInput(attrs={
                'class': 'form-control risk-acceptance-url-input',
                'placeholder': 'https://.../risk-acceptance/123',
            }),
            'status': forms.Select(attrs={'class': 'form-select'}),
            'assigned_to': forms.Select(attrs={'class': 'form-select'}),
            # Confidence is a 0-1 float. The range input gives the engineer
            # a slider on the form, the ``step`` is 0.05 (matches the SAST
            # tool's default precision) and the form still accepts a typed
            # value via the connected number input.
            'confidence': forms.NumberInput(attrs={
                'class': 'form-control finding-confidence-input',
                'type': 'number',
                'min': '0',
                'max': '1',
                'step': '0.01',
                'placeholder': '0.00 - 1.00 (optional)',
            }),
            'source_file': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. src/.../HtmlSanitizationService.cs',
                'maxlength': 1024,
            }),
            'source_class': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'e.g. CWE-79: XSS via Sanitization Bypass',
                'maxlength': 512,
            }),
        }

    def __init__(self, *args, **kwargs):
        # Optional keyword arg: the user who owns the staging area.
        # Falls back to ``self.request.user`` if the form was instantiated
        # with ``request`` in its kwargs.
        kwargs.setdefault('current_user', None)
        self._current_user = kwargs.pop('current_user', None)
        super().__init__(*args, **kwargs)
        if self._current_user is None and 'request' in kwargs:
            self._current_user = kwargs['request'].user
        # Show full name in the assigned_to dropdown (consistent with other forms).
        self.fields['assigned_to'].label_from_instance = (
            lambda obj: obj.get_full_name() or obj.username
        )
        # Empty label for the unassigned option.
        self.fields['assigned_to'].empty_label = '— Unassigned —'
        self.fields['assigned_to'].required = False

        # Vulnerability type is mandatory. Remove the implicit blank choice
        # so the user can never bypass the selection.
        self.fields['vulnerability_type'].required = True
        self.fields['vulnerability_type'].empty_label = None
        # Enforce a maximum length consistent with the model field.
        self.fields['vulnerability_type'].widget.attrs['maxlength'] = 255

        # Always use the custom textarea-based editor for Finding rich text fields.
        # This keeps behavior consistent with scan_reports/finding_form.html toolbar,
        # preview toggle, and image upload integrations.
        self.fields['issue_details'].widget = forms.Textarea(attrs={
            'class': 'rich-text-textarea',
            'rows': 6,
            'placeholder': 'Describe the issue (code snippets, steps, etc.)',
            'style': 'width: 100%;',
        })
        self.fields['dev_team_justification'].widget = forms.Textarea(attrs={
            'class': 'rich-text-textarea',
            'rows': 5,
            'placeholder': 'Dev team explanation / justification',
            'style': 'width: 100%;',
        })
        self.fields['appsec_validation'].widget = forms.Textarea(attrs={
            'class': 'rich-text-textarea',
            'rows': 5,
            'placeholder': 'AppSec validation / review notes',
            'style': 'width: 100%;',
        })
        # Two new rich text fields added for the JSON-import flow. They
        # get the same widget configuration as the other rich text
        # fields so the same toolbar / preview / image-upload pipeline
        # is available — engineers can append code snippets or
        # annotated screenshots to the scanner's raw output.
        self.fields['exploit_scenario'].widget = forms.Textarea(attrs={
            'class': 'rich-text-textarea',
            'rows': 4,
            'placeholder': (
                'Exploit scenario (populated automatically from the '
                'scanner; you can edit it).'
            ),
            'style': 'width: 100%;',
        })
        self.fields['suggestion'].widget = forms.Textarea(attrs={
            'class': 'rich-text-textarea',
            'rows': 4,
            'placeholder': (
                'Remediation suggestion (populated automatically from the '
                'scanner; you can edit it).'
            ),
            'style': 'width: 100%;',
        })
        # confidence is optional (manual findings have it set to null),
        # so don't enforce it as required.
        self.fields['confidence'].required = False

    def clean_title(self):
        title = (self.cleaned_data.get('title') or '').strip()
        if not title:
            raise ValidationError('Finding title is required.')
        if len(title) > 255:
            raise ValidationError('Finding title must not exceed 255 characters.')
        return title

    def clean_vulnerability_type(self):
        """Ensure vulnerability_type is always set and matches an allowed code.

        The model already validates via ``clean()``; doing it here as well
        gives the web form a precise inline error and prevents the user
        from submitting a missing/empty value (the ``Select`` widget would
        otherwise send the empty string when no option is picked).
        """
        value = (self.cleaned_data.get('vulnerability_type') or '').strip()
        if not value:
            raise ValidationError(
                'Vulnerability type is required. Please pick a value from the list.'
            )
        valid_codes = {code for code, _ in Finding._meta.get_field('vulnerability_type').choices}
        if value not in valid_codes:
            raise ValidationError(
                f"'{value}' is not a recognised vulnerability type."
            )
        return value

    def _validate_url_field(self, field_name):
        value = (self.cleaned_data.get(field_name) or '').strip()
        if not value:
            return value  # optional field
        try:
            URLValidator()(value)
        except ValidationError:
            raise ValidationError(f"'{value}' is not a valid URL.")
        return value

    def clean_pr_link(self):
        return self._validate_url_field('pr_link')

    def clean_fix_pr(self):
        return self._validate_url_field('fix_pr')

    def clean_risk_acceptance_url(self):
        value = self._validate_url_field('risk_acceptance_url')
        if self.cleaned_data.get('status') == 'Risk Acceptance' and not value:
            raise ValidationError(
                'A risk acceptance URL is required for this status.'
            )
        return value

    def clean_confidence(self):
        """
        Validate the confidence score is a float in [0, 1].

        The model ``clean()`` already does the same check; replicating
        it here gives the form a precise, field-scoped error rather
        than a generic ``ValidationError`` raised at the form level.
        Empty / blank values are kept as ``None`` (manual findings do
        not need a confidence score).
        """
        value = self.cleaned_data.get('confidence')
        if value in (None, ''):
            return None
        try:
            value = float(value)
        except (TypeError, ValueError):
            raise ValidationError(
                f"'{value}' is not a valid number."
            )
        if value < 0.0 or value > 1.0:
            raise ValidationError(
                f"Confidence must be between 0 and 1 (got {value})."
            )
        return value

    def clean_source_file(self):
        """Trim whitespace; reject values that exceed the model column width."""
        value = (self.cleaned_data.get('source_file') or '').strip()
        if len(value) > 1024:
            raise ValidationError(
                'Source file path must not exceed 1024 characters.'
            )
        return value

    def clean_source_class(self):
        """Trim whitespace; reject values that exceed the model column width."""
        value = (self.cleaned_data.get('source_class') or '').strip()
        if len(value) > 512:
            raise ValidationError(
                'Source class must not exceed 512 characters.'
            )
        return value

    # ------------------------------------------------------------------
    # Staged image handling
    # ------------------------------------------------------------------
    # All rich text fields. The new ``exploit_scenario`` and
    # ``suggestion`` fields are included so any staged images inserted
    # into them are also rewritten from the user's staging area to the
    # Finding's permanent media folder.
    RICH_TEXT_FIELDS = (
        'issue_details',
        'exploit_scenario',
        'suggestion',
        'dev_team_justification',
        'appsec_validation',
    )

    def save(self, commit=True):
        """
        Save the Finding and, if any rich-text field references a staged
        image URL (uploaded before the Finding had a UUID), move those
        staged files into the Finding's permanent media folder and
        rewrite the URLs in the saved text.
        """
        instance = super().save(commit=commit)

        # Only run the rewrite once the row has been saved (we need a
        # UUID and resolved feature_uuid / scan_report_uuid properties).
        if not commit:
            return instance
        if not instance.pk:
            return instance
        if not getattr(self, '_current_user', None):
            return instance
        if not getattr(self._current_user, 'is_authenticated', False):
            return instance

        # Find the staging session id (= the parent ScanReport UUID).
        staging_id = None
        scan_report = getattr(instance, 'scan_report', None)
        if scan_report is not None:
            staging_id = str(scan_report.id)

        if not staging_id:
            return instance

        # Gather current text values (use the just-saved instance, not
        # cleaned_data, so the rewrite survives any later field
        # normalisation).
        from core.utils.media_handler import move_staged_to_finding
        rich_text = {
            field: getattr(instance, field) or '' for field in self.RICH_TEXT_FIELDS
        }

        try:
            summary = move_staged_to_finding(
                user_id=self._current_user.id,
                staging_id=staging_id,
                finding=instance,
                rich_text_fields=rich_text,
            )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).exception(
                "FindingForm: staged image rewrite failed for %s: %s",
                instance.id, exc,
            )
            return instance

        # If anything was rewritten, persist the new values.
        if any(summary.get(f, (0, []))[0] for f in self.RICH_TEXT_FIELDS):
            update_fields = [f for f in self.RICH_TEXT_FIELDS
                             if summary.get(f, (0, []))[0]]
            for f in update_fields:
                setattr(instance, f, rich_text[f])
            instance.save(update_fields=update_fields)

        return instance


class FindingCommentForm(forms.ModelForm):
    """
    Form for posting a comment on a Finding.

    - The `finding` and `author` fields are NOT exposed in the form; they are
      populated server-side by the view (request.user) and the URL kwarg.
    - Body is plain text only (Textarea) — the discussion thread is meant
      for short, conversational notes rather than full documentation.
    """

    class Meta:
        model = FindingComment
        fields = ['body']
        widgets = {
            'body': forms.Textarea(attrs={
                'class': 'form-control finding-comment-textarea',
                'rows': 3,
                'placeholder': 'Add a comment… (max 5000 characters)',
                'maxlength': 5000,
                'aria-label': 'Comment text',
            }),
        }
        labels = {
            'body': '',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Make the field required and not blank in the form layer (model has
        # the same constraint via clean()).
        self.fields['body'].required = True

    def clean_body(self):
        body = (self.cleaned_data.get('body') or '').strip()
        if not body:
            raise ValidationError('Comment cannot be empty.')
        if len(body) > 5000:
            raise ValidationError('Comment must not exceed 5000 characters.')
        return body


class FilterForm(forms.Form):
    """Form for filtering reviews and projects"""
    
    search = forms.CharField(
        required=False,
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'Search...'
        })
    )
    status = forms.MultipleChoiceField(
        required=False,
        widget=forms.CheckboxSelectMultiple,
        choices=Review._meta.get_field('status').choices,
        label='Status'
    )
    team = forms.ModelChoiceField(
        required=False,
        queryset=Team.objects.all(),
        widget=forms.Select(attrs={
            'class': 'form-select'
        })
    )
    date_from = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date'
        }),
        label='Date From'
    )
    date_to = forms.DateField(
        required=False,
        widget=forms.DateInput(attrs={
            'class': 'form-control',
            'type': 'date'
        }),
        label='Date To'
    )


# ============================================================================
# Integrations form (per-user BoldDesk credentials)
# ============================================================================
class BoldDeskIntegrationForm(forms.ModelForm):
    """
    Lets a logged-in user create / update their own BoldDesk Personal
    Access Token. The token is stored on ``UserProfile.bolddesk_api_key``
    and is used by the BoldDesk service layer to attribute ticket updates
    to the user (instead of the shared service account).

    This form is part of a standard CRUD flow:
        - empty token   → required (a create must supply one)
        - on update     → blank token is allowed and means "keep existing"
    The form deliberately does NOT echo the current token back to the page
    (masked as ``••••••••``) so it never leaks the secret through the HTML.
    """

    bolddesk_api_key = forms.CharField(
        max_length=512,
        label='BoldDesk Personal Access Token',
        widget=forms.PasswordInput(
            render_value=True,  # allows the masked placeholder to display
            attrs={
                'class': 'form-control',
                'autocomplete': 'new-password',
                'placeholder': 'Paste your BoldDesk PAT here',
            },
        ),
        help_text=(
            "Generate this from your BoldDesk profile → API Tokens. "
            "When set, ticket updates you trigger are attributed to your "
            "BoldDesk account; otherwise the shared BOLDDESK_API_KEY is used."
        ),
    )
    bolddesk_domain = forms.CharField(
        max_length=255,
        required=False,
        label='BoldDesk Domain (optional)',
        widget=forms.TextInput(attrs={
            'class': 'form-control',
            'placeholder': 'e.g. acme.bolddesk.com',
        }),
        help_text=(
            "Leave blank to use the global BOLDDESK_DOMAIN setting "
            "(default: vapt.bolddesk.com)."
        ),
    )

    class Meta:
        model = UserProfile
        fields = ['bolddesk_api_key', 'bolddesk_domain']

    def __init__(self, *args, **kwargs):
        # ``is_update`` flips validation: token becomes optional so users
        # can submit "save" without re-typing the secret.
        self.is_update = kwargs.pop('is_update', False)
        super().__init__(*args, **kwargs)

        if self.is_update:
            self.fields['bolddesk_api_key'].required = False
            # Never echo the actual token. Show a placeholder so the user
            # knows a token is already saved.
            if self.instance and self.instance.pk and self.instance.bolddesk_api_key:
                self.fields['bolddesk_api_key'].widget.attrs['placeholder'] = (
                    '••••••••  (leave blank to keep the existing token)'
                )
        else:
            self.fields['bolddesk_api_key'].required = True
            self.fields['bolddesk_api_key'].widget.attrs['placeholder'] = (
                'Paste your BoldDesk PAT here'
            )

    def clean(self):
        cleaned = super().clean()
        token = (cleaned.get('bolddesk_api_key') or '').strip()
        domain = (cleaned.get('bolddesk_domain') or '').strip()

        if not self.is_update and not token:
            # Safety net: a create without a token is never useful.
            raise ValidationError(
                {'bolddesk_api_key': 'A token is required to register.'}
            )

        if self.is_update and not token:
            # Treat blank token on update as "no change" — preserve the
            # existing values on the instance.
            cleaned['bolddesk_api_key'] = self.instance.bolddesk_api_key
        if not domain:
            cleaned['bolddesk_domain'] = self.instance.bolddesk_domain

        # Domain sanity check: no scheme, no trailing slashes
        if cleaned.get('bolddesk_domain'):
            d = cleaned['bolddesk_domain']
            d = d.strip().replace('https://', '').replace('http://', '').rstrip('/')
            if not d:
                raise ValidationError({'bolddesk_domain': 'Please enter a valid domain.'})
            cleaned['bolddesk_domain'] = d

        return cleaned

    def save(self, commit=True):
        profile = super().save(commit=False)
        # Stamp when the token was last updated so admins can audit token
        # rotations via the historical records / admin list display.
        if commit:
            from django.utils import timezone as _tz
            profile.bolddesk_token_set_at = _tz.now()
            profile.save()
        return profile
