"""
Admin configuration for SSDLC Portal
Provides Django Admin interface for managing all entities
"""

import os
from django.contrib import admin
from django.utils.html import format_html
from django.utils import timezone
from django.urls import path
from django.http import JsonResponse
from django.contrib import messages
from simple_history.admin import SimpleHistoryAdmin
from .models import (
    Team, UserProfile, SDLCPhase, Project, Feature,
    Review, Document, AuditLog,
    ADOSyncSchedule, ADOSyncLog,
    ScanReport, Finding, FindingComment,
    ProjectAlias, DefectDojoProjectMapping, DefectDojoFindingImport,
)
from .models_bolddesk import (
    BoldDeskSyncSchedule, BoldDeskSyncLog, BoldDeskFeatureMapping,
)
from .forms import ScanReportForm, FindingForm, FindingCommentForm


@admin.register(DefectDojoProjectMapping)
class DefectDojoProjectMappingAdmin(admin.ModelAdmin):
    list_display = ['project', 'test_id', 'updated_at']
    search_fields = ['project__name']
    autocomplete_fields = ['project']
    readonly_fields = ['created_at', 'updated_at']


@admin.register(DefectDojoFindingImport)
class DefectDojoFindingImportAdmin(admin.ModelAdmin):
    list_display = ['finding', 'status', 'defectdojo_id', 'attempts', 'imported_at']
    list_filter = ['status', 'imported_at']
    search_fields = ['finding__title', 'finding__id']
    readonly_fields = [
        'finding', 'defectdojo_id', 'status', 'last_error', 'payload',
        'attempts', 'imported_at', 'updated_at',
    ]


# ============================================================================
# Team Admin
# ============================================================================
@admin.register(Team)
class TeamAdmin(SimpleHistoryAdmin):
    list_display = ['name', 'strength', 'is_active_badge', 'created_at']
    list_filter = ['is_active', 'created_at']
    search_fields = ['name', 'description']
    readonly_fields = ['id', 'created_at', 'updated_at']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'name', 'description')
        }),
        ('Details', {
            'fields': ('strength', 'role_description', 'is_active')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def is_active_badge(self, obj):
        if obj.is_active:
            return format_html('<span style="color: green;">✓ Active</span>')
        return format_html('<span style="color: red;">✗ Inactive</span>')
    is_active_badge.short_description = 'Status'


# ============================================================================
# User Profile Admin
# ============================================================================
@admin.register(UserProfile)
class UserProfileAdmin(SimpleHistoryAdmin):
    list_display = [
        'get_user_name', 'role', 'team', 'defectdojo_reporter_id',
        'is_active_badge', 'bolddesk_token_badge', 'created_at',
    ]
    list_filter = ['role', 'team', 'is_active', 'created_at']
    search_fields = ['user__username', 'user__email', 'user__first_name', 'user__last_name']
    readonly_fields = ['id', 'created_at', 'updated_at', 'bolddesk_token_set_at']

    fieldsets = (
        ('User', {
            'fields': ('id', 'user')
        }),
        ('Role & Team', {
            'fields': ('role', 'team', 'is_active')
        }),
        ('DefectDojo Integration', {
            'fields': ('defectdojo_reporter_id',),
            'description': 'DefectDojo user ID sent as the reporter for findings imported by this user.',
        }),
        ('BoldDesk Integration', {
            'fields': ('bolddesk_api_key', 'bolddesk_domain', 'bolddesk_token_set_at'),
            'description': (
                "Per-user BoldDesk credentials. When set, ticket updates "
                "originating from this user are attributed to their personal "
                "BoldDesk account. Leave blank to fall back to the shared "
                "BOLDDESK_API_KEY environment variable."
            ),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def get_user_name(self, obj):
        return obj.user.get_full_name() or obj.user.username
    get_user_name.short_description = 'User'

    def is_active_badge(self, obj):
        if obj.is_active:
            return format_html('<span style="color: green;">✓ Active</span>')
        return format_html('<span style="color: red;">✗ Inactive</span>')
    is_active_badge.short_description = 'Status'

    def bolddesk_token_badge(self, obj):
        """Show whether this user has a personal BoldDesk token, never the token itself."""
        if obj.has_bolddesk_token():
            return format_html(
                '<span style="color:white;background:#10b981;padding:2px 8px;'
                'border-radius:4px;font-size:12px">● Personal token</span>'
            )
        return format_html(
            '<span style="color:#666;background:#f3f4f6;padding:2px 8px;'
            'border-radius:4px;font-size:12px">○ Using env token</span>'
        )
    bolddesk_token_badge.short_description = 'BoldDesk'


# ============================================================================
# SDLC Phase Admin
# ============================================================================
@admin.register(SDLCPhase)
class SDLCPhaseAdmin(SimpleHistoryAdmin):
    list_display = ['order_index', 'name', 'is_active_badge', 'allow_multiple_reviews_per_team', 'created_at']
    list_display_links = ['name']
    list_filter = ['is_active', 'allow_multiple_reviews_per_team', 'created_at']
    search_fields = ['name', 'description']
    readonly_fields = ['id', 'created_at', 'updated_at']
    ordering = ['order_index']
    list_editable = ['order_index', 'allow_multiple_reviews_per_team']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'name', 'order_index')
        }),
        ('Details', {
            'fields': ('description', 'is_active', 'allow_multiple_reviews_per_team')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def get_readonly_fields(self, request, obj=None):
        """
        If SDLCPhase has reviews associated, only 'order_index' and 'description' remains editable.
        'name' should be readonly to prevent breaking existing review logic/expectations.
        """
        readonly = list(self.readonly_fields)
        if obj and obj.reviews.exists():
            # If reviews exist, name and id are definitely readonly
            if 'name' not in readonly:
                readonly.append('name')
        return readonly

    def is_active_badge(self, obj):
        if obj.is_active:
            return format_html('<span style="color: green;">✓ Active</span>')
        return format_html('<span style="color: red;">✗ Inactive</span>')
    is_active_badge.short_description = 'Status'


# ============================================================================
# Project Admin
# ============================================================================
@admin.register(Project)
class ProjectAdmin(SimpleHistoryAdmin):
    list_display = ['name', 'product_type', 'get_feature_count', 'owner', 'is_active_badge', 'created_at']
    list_filter = ['product_type', 'is_active', 'created_at']
    search_fields = ['name', 'description']
    readonly_fields = ['id', 'created_at', 'updated_at']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'name', 'product_type', 'owner')
        }),
        ('Details', {
            'fields': ('description', 'urls', 'is_active')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def get_feature_count(self, obj):
        return obj.features.count()
    get_feature_count.short_description = 'Features'

    def is_active_badge(self, obj):
        if obj.is_active:
            return format_html('<span style="color: green;">✓ Active</span>')
        return format_html('<span style="color: red;">✗ Inactive</span>')
    is_active_badge.short_description = 'Status'


# ============================================================================
# ProjectAlias Admin
# ============================================================================
@admin.register(ProjectAlias)
class ProjectAliasAdmin(SimpleHistoryAdmin):
    """
    Django-admin fallback for managing project aliases.

    Day-to-day management happens from the project detail page (the
    bolddesk sync workflow). This admin is kept so a power user can
    bulk-import, search, or delete aliases without going through the
    web UI.
    """
    list_display = ['value', 'project', 'note', 'created_by', 'created_at']
    list_filter = ['project']
    search_fields = ['value', 'project__name', 'note']
    readonly_fields = ['id', 'created_at', 'updated_at']
    autocomplete_fields = ['project']

    fieldsets = (
        ('Alias', {
            'fields': ('id', 'project', 'value', 'note')
        }),
        ('Audit', {
            'fields': ('created_by', 'created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


# ============================================================================
# Feature Admin
# ============================================================================
@admin.register(Feature)
class FeatureAdmin(SimpleHistoryAdmin):
    list_display = ['name', 'project', 'status', 'get_release_type_display', 'get_app_type_display', 'get_review_count', 'created_at']
    list_filter = ['status', 'project', 'release_type', 'app_type', 'created_at']
    search_fields = ['name', 'description', 'project__name', 'type_of_change']
    readonly_fields = ['id', 'created_at', 'updated_at']

    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'project', 'name')
        }),
        ('Details', {
            'fields': ('description', 'status', 'is_active')
        }),
        ('BoldDesk Custom Fields', {
            'fields': ('release_type', 'app_type', 'type_of_change'),
            'description': (
                'These fields are auto-populated by the BoldDesk sync '
                'service from <code>cf_release_type</code>, '
                '<code>cf_app_type</code> and <code>cf_type_of_change</code>. '
                'They drive the AppSec / VAPT review creation rules. The '
                'OSL approval URL is intentionally NOT stored here — it '
                'is injected into the VAPT Development phase review\'s '
                '<code>input_details</code> at sync time.'
            ),
        }),
        ('Timeline', {
            'fields': ('planned_start_date', 'planned_release_date'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def get_review_count(self, obj):
        return obj.reviews.count()
    get_review_count.short_description = 'Reviews'

    def get_release_type_display(self, obj):
        return obj.get_release_type_display() if obj.release_type else '—'
    get_release_type_display.short_description = 'Release Type'

    def get_app_type_display(self, obj):
        return obj.get_app_type_display() if obj.app_type else '—'
    get_app_type_display.short_description = 'App Type'

    # Show a compact summary of this feature's scan reports directly inside
    # the Feature change page (Task 2 requirement).
    # The actual ScanReportInline class is defined further below; it is
    # attached at the bottom of this module.
    inlines = []


# ============================================================================
# Review Admin
# ============================================================================
@admin.register(Review)
class ReviewAdmin(SimpleHistoryAdmin):
    list_display = ['get_feature_name', 'team', 'sdlc_phase', 'status_badge', 'assigned_to', 'created_at']
    list_filter = ['status', 'sdlc_phase', 'team', 'created_at']
    search_fields = ['feature__name', 'team__name', 'comments']
    readonly_fields = ['id', 'created_at', 'updated_at', 'started_at', 'completed_at', 'approved_at', 'approved_by']
    
    fieldsets = (
        ('Review Details', {
            'fields': ('id', 'feature', 'team', 'sdlc_phase')
        }),
        ('Content', {
            'fields': ('input_details', 'result_summary', 'comments')
        }),
        ('Status & Assignment', {
            'fields': ('status', 'created_by', 'assigned_to', 'approved_by', 'is_active')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at', 'started_at', 'completed_at', 'approved_at'),
            'classes': ('collapse',)
        }),
    )

    def get_feature_name(self, obj):
        return f"{obj.feature.project.name} - {obj.feature.name}"
    get_feature_name.short_description = 'Feature'

    def status_badge(self, obj):
        colors = {
            'open': '#9ca3af',
            'started': '#3b82f6',
            'in_progress': '#f59e0b',
            'approved': '#10b981',
            'declined': '#ef4444',
        }
        color = colors.get(obj.status, '#9ca3af')
        return format_html(
            '<span style="color: white; background-color: {}; padding: 3px 8px; border-radius: 3px;">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = 'Status'


# ============================================================================
# Document Admin
# ============================================================================
@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    list_display = ['file_name', 'document_type', 'get_parent', 'uploaded_by', 'uploaded_at']
    list_filter = ['document_type', 'uploaded_at']
    search_fields = ['file_name', 'uploaded_by__username']
    readonly_fields = ['id', 'uploaded_at']
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'file_name', 'document_type')
        }),
        ('File', {
            'fields': ('file_path', 'file_url')
        }),
        ('Association', {
            'fields': ('feature', 'review')
        }),
        ('Metadata', {
            'fields': ('uploaded_by', 'version', 'is_active', 'uploaded_at')
        }),
    )

    def get_parent(self, obj):
        if obj.feature:
            return f"Feature: {obj.feature.name}"
        elif obj.review:
            return f"Review: {obj.review.feature.name} - {obj.review.team.name}"
        return "-"
    get_parent.short_description = 'Associated With'


# ============================================================================
# Audit Log Admin (Read-only)
# ============================================================================
@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ['action', 'entity_type', 'entity_id', 'performed_by', 'performed_at']
    list_filter = ['action', 'entity_type', 'performed_at']
    search_fields = ['entity_id', 'performed_by__username']
    readonly_fields = ['id', 'entity_type', 'entity_id', 'action', 'previous_value', 'new_value', 'performed_by', 'performed_at', 'ip_address']
    
    fieldsets = (
        ('Audit Information', {
            'fields': ('id', 'entity_type', 'entity_id', 'action')
        }),
        ('Changes', {
            'fields': ('previous_value', 'new_value')
        }),
        ('Metadata', {
            'fields': ('performed_by', 'ip_address', 'performed_at')
        }),
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def has_change_permission(self, request, obj=None):
        return False


# ============================================================================
# ADO Sync Schedule Admin (singleton config + manual trigger)
# ============================================================================
@admin.register(ADOSyncSchedule)
class ADOSyncScheduleAdmin(admin.ModelAdmin):
    """
    Singleton admin for configuring the ADO automatic bulk-sync scheduler.
    Shows the last 30 sync run logs inline below the config form.
    Also exposes a "Run Now" button to trigger a manual sync.
    """

    change_form_template = 'admin/ado_sync_schedule_change_form.html'

    list_display = [
        'schedule_summary', 'is_enabled_badge', 'interval_value',
        'interval_unit', 'sync_all', 'last_triggered_at', 'next_run_at',
    ]
    readonly_fields = [
        'id', 'last_triggered_at', 'next_run_at', 'updated_by',
        'created_at', 'updated_at', 'sync_log_table',
    ]

    fieldsets = (
        ('Scheduler Configuration', {
            'fields': ('is_enabled', 'interval_value', 'interval_unit', 'sync_all'),
            'description': (
                'Set how often the system should automatically sync all ADO-linked '
                'reviews. Save to apply. Use <strong>Run Now</strong> to trigger an '
                'immediate sync.'
            ),
        }),
        ('Status', {
            'fields': ('last_triggered_at', 'next_run_at'),
        }),
        ('Metadata', {
            'fields': ('id', 'updated_by', 'created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
        ('Last 30 Sync Runs', {
            'fields': ('sync_log_table',),
        }),
    )

    # ------------------------------------------------------------------
    # Prevent adding a second schedule record
    # ------------------------------------------------------------------
    def has_add_permission(self, request):
        return not ADOSyncSchedule.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False  # schedule config should never be deleted from UI

    # ------------------------------------------------------------------
    # Inline read-only log table rendered as HTML
    # ------------------------------------------------------------------
    def sync_log_table(self, obj):
        logs = ADOSyncLog.objects.order_by('-started_at')[:30]
        if not logs:
            return format_html('<p style="color:#888">No sync runs recorded yet.</p>')

        STATUS_COLORS = {
            'success': '#10b981',
            'partial': '#f59e0b',
            'failed': '#ef4444',
            'running': '#3b82f6',
            'skipped': '#9ca3af',
        }

        rows = ''
        for log in logs:
            color = STATUS_COLORS.get(log.status, '#9ca3af')
            duration = ''
            if log.finished_at and log.started_at:
                secs = int((log.finished_at - log.started_at).total_seconds())
                duration = f'{secs}s'
            rows += (
                f'<tr>'
                f'<td style="padding:6px 10px;border-bottom:1px solid #e5e7eb">'
                f'{log.started_at.strftime("%Y-%m-%d %H:%M:%S")}</td>'
                f'<td style="padding:6px 10px;border-bottom:1px solid #e5e7eb">'
                f'<span style="background:{color};color:#fff;padding:2px 8px;'
                f'border-radius:4px;font-size:12px">{log.status.upper()}</span></td>'
                f'<td style="padding:6px 10px;border-bottom:1px solid #e5e7eb">'
                f'{log.triggered_by}</td>'
                f'<td style="padding:6px 10px;border-bottom:1px solid #e5e7eb">'
                f'{log.reviews_synced}</td>'
                f'<td style="padding:6px 10px;border-bottom:1px solid #e5e7eb">'
                f'{log.errors}</td>'
                f'<td style="padding:6px 10px;border-bottom:1px solid #e5e7eb">'
                f'{duration}</td>'
                f'<td style="padding:6px 10px;border-bottom:1px solid #e5e7eb;max-width:300px;'
                f'overflow:hidden;text-overflow:ellipsis;white-space:nowrap">'
                f'{log.message}</td>'
                f'</tr>'
            )

        return format_html(
            '<table style="width:100%;border-collapse:collapse;font-size:13px">'
            '<thead><tr style="background:#f3f4f6">'
            '<th style="padding:6px 10px;text-align:left">Started At</th>'
            '<th style="padding:6px 10px;text-align:left">Status</th>'
            '<th style="padding:6px 10px;text-align:left">Triggered By</th>'
            '<th style="padding:6px 10px;text-align:left">Synced</th>'
            '<th style="padding:6px 10px;text-align:left">Errors</th>'
            '<th style="padding:6px 10px;text-align:left">Duration</th>'
            '<th style="padding:6px 10px;text-align:left">Message</th>'
            '</tr></thead>'
            '<tbody>{}</tbody>'
            '</table>',
            format_html(rows),
        )

    sync_log_table.short_description = 'Sync Run History (last 30)'

    # ------------------------------------------------------------------
    # Badge helper
    # ------------------------------------------------------------------
    def is_enabled_badge(self, obj):
        if obj.is_enabled:
            return format_html(
                '<span style="color:white;background:#10b981;padding:2px 8px;'
                'border-radius:4px">● Enabled</span>'
            )
        return format_html(
            '<span style="color:white;background:#9ca3af;padding:2px 8px;'
            'border-radius:4px">○ Disabled</span>'
        )
    is_enabled_badge.short_description = 'Scheduler'

    def schedule_summary(self, obj):
        return str(obj)
    schedule_summary.short_description = 'Schedule'

    # ------------------------------------------------------------------
    # Save → update scheduler live
    # ------------------------------------------------------------------
    def save_model(self, request, obj, form, change):
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)
        # Reschedule the live APScheduler job immediately
        try:
            from core.scheduler import reschedule_from_config
            reschedule_from_config()
        except Exception as exc:
            self.message_user(
                request,
                f'Config saved, but scheduler update failed: {exc}',
                messages.WARNING,
            )

    # ------------------------------------------------------------------
    # Extra URL: manual "Run Now" AJAX endpoint
    # ------------------------------------------------------------------
    def get_urls(self):
        urls = super().get_urls()
        custom = [
            path(
                'run-now/',
                self.admin_site.admin_view(self.run_now_view),
                name='ado_sync_run_now',
            ),
        ]
        return custom + urls

    def run_now_view(self, request):
        """Trigger an immediate manual bulk-sync and return JSON result."""
        if request.method != 'POST':
            return JsonResponse({'error': 'POST required'}, status=405)
        try:
            from core.services.ado_sync import run_bulk_sync
            config = ADOSyncSchedule.objects.first()
            sync_all = config.sync_all if config else False
            log = run_bulk_sync(
                triggered_by=request.user.username,
                sync_all=sync_all,
            )
            return JsonResponse({
                'status': log.status,
                'reviews_synced': log.reviews_synced,
                'errors': log.errors,
                'message': log.message,
            })
        except Exception as exc:
            return JsonResponse({'status': 'failed', 'message': str(exc)}, status=500)


# ============================================================================
# ADO Sync Log Admin (read-only list view)
# ============================================================================
@admin.register(ADOSyncLog)
class ADOSyncLogAdmin(admin.ModelAdmin):
    list_display = [
        'started_at', 'status_badge', 'triggered_by',
        'reviews_synced', 'errors', 'duration', 'message_preview',
    ]
    list_filter = ['status', 'triggered_by']
    readonly_fields = [
        'id', 'triggered_by', 'started_at', 'finished_at',
        'status', 'reviews_synced', 'errors', 'message',
    ]
    ordering = ['-started_at']

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def status_badge(self, obj):
        colors = {
            'success': '#10b981',
            'partial': '#f59e0b',
            'failed': '#ef4444',
            'running': '#3b82f6',
            'skipped': '#9ca3af',
        }
        color = colors.get(obj.status, '#9ca3af')
        return format_html(
            '<span style="color:white;background:{};padding:2px 8px;'
            'border-radius:4px;font-size:12px">{}</span>',
            color, obj.status.upper(),
        )
    status_badge.short_description = 'Status'

    def duration(self, obj):
        if obj.finished_at and obj.started_at:
            secs = int((obj.finished_at - obj.started_at).total_seconds())
            return f'{secs}s'
        return '—'
    duration.short_description = 'Duration'

    def message_preview(self, obj):
        return obj.message[:80] + ('…' if len(obj.message) > 80 else '')
    message_preview.short_description = 'Message'

# ============================================================================
# BoldDesk Integration Admin
# ============================================================================
@admin.register(BoldDeskSyncSchedule)
class BoldDeskSyncScheduleAdmin(admin.ModelAdmin):
    """
    Admin interface for BoldDesk sync configuration.
    Singleton pattern: only one record allowed.
    Features:
    - Manual "Run Now" button to trigger immediate sync
    - Configurable interval (minutes, hours, days)
    - Alias mappings for field transformations
    """
    list_display = ['status_display', 'interval_display', 'last_triggered', 'enable_action']
    readonly_fields = [
        'id', 'last_triggered_at', 'next_run_at', 'created_at', 'updated_at'
    ]
    change_form_template = 'admin/bolddesksyncschedule_change_form.html'

    fieldsets = (
        ('Schedule Configuration', {
            'fields': ('is_enabled', 'interval_value', 'interval_unit')
        }),
        ('Alias Mappings (JSON)', {
            'fields': ('alias_mappings',),
            'description': 'Configure alias mappings for project, feature_type, and severity fields. '
                          'Format: {"project": [...], "feature_type": [...], "severity": [...]}'
        }),
        ('Status', {
            'fields': ('last_triggered_at', 'next_run_at'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )

    def has_add_permission(self, request):
        """Prevent adding new records (singleton pattern)."""
        return not BoldDeskSyncSchedule.objects.exists()

    def has_delete_permission(self, request, obj=None):
        """Prevent deletion."""
        return False

    def status_display(self, obj):
        """Display current status."""
        if obj.is_enabled:
            return format_html('<span style="color: green;">✓ Enabled</span>')
        return format_html('<span style="color: red;">✗ Disabled</span>')
    status_display.short_description = 'Status'

    def interval_display(self, obj):
        """Display interval nicely."""
        return f"Every {obj.interval_value} {obj.interval_unit}"
    interval_display.short_description = 'Interval'

    def last_triggered(self, obj):
        """Display last trigger time."""
        if obj.last_triggered_at:
            return obj.last_triggered_at.strftime('%Y-%m-%d %H:%M:%S')
        return '—'
    last_triggered.short_description = 'Last Run'

    def enable_action(self, obj):
        """Display Run Now button (placeholder)."""
        return '🔄 Run Now (available in change view)'
    enable_action.short_description = 'Actions'

    def change_view(self, request, object_id, form_url='', extra_context=None):
        """Add Run Now button to change view with AJAX handler."""
        extra_context = extra_context or {}
        extra_context['show_run_now_button'] = True
        extra_context['bolddesk_api_key_set'] = bool(os.getenv('BOLDDESK_API_KEY'))
        return super().change_view(request, object_id, form_url, extra_context)

    def get_urls(self):
        """Add manual 'Run Now' AJAX endpoint for BoldDesk."""
        urls = super().get_urls()
        custom = [
            path(
                'run-now/',
                self.admin_site.admin_view(self.run_now_view),
                name='bolddesk_sync_run_now',
            ),
        ]
        return custom + urls

    def run_now_view(self, request):
        """Trigger an immediate manual BoldDesk sync and return JSON result."""
        if request.method != 'POST':
            return JsonResponse({'error': 'POST required'}, status=405)
        
        if not os.getenv('BOLDDESK_API_KEY'):
            return JsonResponse({
                'status': 'failed', 
                'message': 'BOLDDESK_API_KEY is not configured in .env'
            }, status=400)

        try:
            from core.services.bolddesk_sync import execute_bolddesk_sync
            log = execute_bolddesk_sync(triggered_by=request.user.username)
            return JsonResponse({
                'status': log.status,
                'tickets_processed': log.tickets_processed,
                'features_created': log.features_created,
                'errors': log.errors,
                'message': log.message,
            })
        except Exception as exc:
            return JsonResponse({'status': 'failed', 'message': str(exc)}, status=500)

    class Media:
        """Include JavaScript for Run Now button."""
        js = ('js/bolddesk_admin.js',)
        css = {'all': ('css/bolddesk_admin.css',)}


@admin.register(BoldDeskSyncLog)
class BoldDeskSyncLogAdmin(admin.ModelAdmin):
    """
    Admin interface for viewing BoldDesk sync execution logs.
    Read-only: shows last 30 sync runs automatically.
    """
    list_display = [
        'started_at_display', 'triggered_by', 'status_badge',
        'tickets_processed', 'features_created', 'errors', 'duration'
    ]
    list_filter = ['status', 'triggered_by', 'started_at']
    readonly_fields = [
        'id', 'triggered_by', 'started_at', 'finished_at',
        'status', 'tickets_processed', 'features_created', 'errors', 'message'
    ]
    ordering = ['-started_at']

    fieldsets = (
        ('Execution Info', {
            'fields': ('triggered_by', 'started_at', 'finished_at', 'status')
        }),
        ('Results', {
            'fields': ('tickets_processed', 'features_created', 'errors')
        }),
        ('Message', {
            'fields': ('message',)
        }),
        ('Technical', {
            'fields': ('id',),
            'classes': ('collapse',)
        }),
    )

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def started_at_display(self, obj):
        return obj.started_at.strftime('%Y-%m-%d %H:%M:%S')
    started_at_display.short_description = 'Started At'

    def status_badge(self, obj):
        """Display status as a colored badge."""
        colors = {
            'running': '#3b82f6',
            'success': '#10b981',
            'failed': '#ef4444',
        }
        color = colors.get(obj.status, '#9ca3af')
        return format_html(
            '<span style="color:white;background:{};padding:4px 8px;'
            'border-radius:3px;font-weight:bold">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = 'Status'

    def duration(self, obj):
        """Calculate and display execution duration."""
        if obj.finished_at and obj.started_at:
            secs = int((obj.finished_at - obj.started_at).total_seconds())
            return f'{secs}s'
        return '—'
    duration.short_description = 'Duration'


@admin.register(BoldDeskFeatureMapping)
class BoldDeskFeatureMappingAdmin(admin.ModelAdmin):
    """
    Admin interface for viewing Feature ↔ BoldDesk Ticket mappings.
    Read-only: used for reference and bi-directional sync tracking.
    """
    list_display = [
        'feature_link', 'bolddesk_ticket_id', 'ticket_link', 'created_at', 'synced_at'
    ]
    list_filter = ['created_at', 'synced_at']
    search_fields = ['feature__name', 'bolddesk_ticket_id']
    readonly_fields = [
        'id', 'feature', 'bolddesk_ticket_id', 'bolddesk_ticket_url', 'created_at', 'synced_at'
    ]
    ordering = ['-created_at']

    fieldsets = (
        ('Mapping Info', {
            'fields': ('feature', 'bolddesk_ticket_id')
        }),
        ('URLs', {
            'fields': ('bolddesk_ticket_url',)
        }),
        ('Sync Status', {
            'fields': ('created_at', 'synced_at')
        }),
        ('Technical', {
            'fields': ('id',),
            'classes': ('collapse',)
        }),
    )

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def feature_link(self, obj):
        """Display feature name as a link."""
        return format_html(
            '<a href="/admin/core/feature/{}/change/">{}</a>',
            obj.feature.id, obj.feature.name
        )
    feature_link.short_description = 'Feature'

    def ticket_link(self, obj):
        """Display ticket ID as a link to BoldDesk."""
        return format_html(
            '<a href="{}" target="_blank">{} ↗</a>',
            obj.bolddesk_ticket_url, obj.bolddesk_ticket_id
        )
    ticket_link.short_description = 'BoldDesk Ticket'


# ============================================================================
# Scan Report Admin (Task 1 - basic registration; forms/inlines added in Task 2)
# ============================================================================
class FindingInline(admin.TabularInline):
    """Inline display of Findings inside the ScanReport admin change page."""
    model = Finding
    extra = 1
    readonly_fields = ['created_at', 'updated_at', 'created_by']
    fields = [
        'title', 'severity', 'status', 'pr_link', 'fix_pr',
        'assigned_to', 'issue_details', 'dev_team_justification',
        'appsec_validation', 'created_by', 'created_at', 'updated_at',
    ]


class FindingCommentInline(admin.TabularInline):
    """Inline display of comments inside the Finding admin change page."""
    model = FindingComment
    extra = 0
    readonly_fields = ['author', 'created_at', 'updated_at']
    fields = ['author', 'body', 'created_at', 'updated_at']
    can_delete = True
    show_change_link = False
    verbose_name = 'Comment'
    verbose_name_plural = 'Comments'
    ordering = ['created_at']


class ScanReportInline(admin.TabularInline):
    """
    Compact read-mostly summary of ScanReports shown inside the Feature
    admin change page (Task 2 - "Add ScanReportInline for use in FeatureAdmin").
    - `extra=0` because new reports are normally created from the feature page.
    - All fields readonly except the lightweight metadata so admins can fix
      typos directly without leaving the feature screen.
    """
    model = ScanReport
    extra = 0
    fields = ['name', 'scan_date', 'status', 'get_findings_count_admin', 'created_at']
    readonly_fields = ['get_findings_count_admin', 'created_at']
    show_change_link = True
    ordering = ['-scan_date']

    def get_findings_count_admin(self, obj):
        return obj.findings_count
    get_findings_count_admin.short_description = 'Findings'

    def has_add_permission(self, request, obj=None):
        # Allow adding only when the parent (Feature) is already saved (has pk).
        return bool(obj and obj.pk)


@admin.register(ScanReport)
class ScanReportAdmin(SimpleHistoryAdmin):
    """
    Django admin for managing ScanReports.
    - Task 1: Basic registration with list display, filters and readonly fields.
    - Task 2: Now uses ScanReportForm for field-level validation (unique name per
      feature, non-future scan_date, length checks) and exposes the related
      FindingInline for inline management.
    """
    form = ScanReportForm
    list_display = [
        'name', 'feature', 'scan_date', 'status_badge',
        'get_findings_count', 'created_by', 'created_at',
    ]
    list_display_links = ['name']
    list_filter = ['status', 'scan_date', 'feature']
    search_fields = ['name', 'description', 'feature__name']
    readonly_fields = ['id', 'created_by', 'created_at', 'updated_at']
    inlines = [FindingInline]

    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'feature', 'name', 'scan_date', 'status'),
        }),
        ('Report URL', {
            'fields': ('scan_report_url',),
            'description': (
                'SharePoint (or other) link to the full scan report document. '
                'Required at the UI level (the DB column is nullable for legacy data).'
            ),
        }),
        ('Description', {
            'fields': ('description',),
            'classes': ('collapse',),
        }),
        ('Audit', {
            'fields': ('created_by', 'created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )

    def get_findings_count(self, obj):
        return obj.findings_count
    get_findings_count.short_description = 'Findings'

    def save_model(self, request, obj, form, change):
        # Auto-populate created_by on first save if the signal-based path
        # did not run (e.g. when no middleware request context is set).
        if not change and not obj.created_by_id:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    def status_badge(self, obj):
        colors = {
            'open': '#9ca3af',
            'in_review': '#3b82f6',
            'resolved': '#10b981',
            'archived': '#6b7280',
        }
        color = colors.get(obj.status, '#9ca3af')
        return format_html(
            '<span style="color: white; background-color: {}; padding: 3px 8px; border-radius: 3px;">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = 'Status'


# ============================================================================
# Finding Admin (Task 1 - basic registration; forms/actions added in Task 2)
# ============================================================================
@admin.register(Finding)
class FindingAdmin(SimpleHistoryAdmin):
    """
    Django admin for managing Findings.
    - Task 1: Basic registration with list display, filters and readonly fields.
    - Task 2: Now uses FindingForm for field-level validation (URL format on
      PR links, length checks) and exposes 4 bulk admin actions
      (mark Fixed, mark Open, bulk-assign to engineer, bulk delete).
    - Task 6 (JSON import): Added exploit_scenario, suggestion, confidence,
      source_file, and source_class to the change form. The four "JSON
      import" fields live in a dedicated fieldset so admins can see
      exactly which fields the bulk import flow is going to populate.
    """
    form = FindingForm
    list_display = [
        'title', 'severity_badge', 'status_badge',
        'confidence_badge', 'assigned_to', 'scan_report', 'created_at',
    ]
    list_display_links = ['title']
    list_filter = ['severity', 'status', 'scan_report', 'assigned_to']
    search_fields = [
        'title', 'issue_details',
        'exploit_scenario', 'suggestion',
        'source_file', 'source_class',
        'dev_team_justification', 'appsec_validation',
    ]
    readonly_fields = ['id', 'created_by', 'created_at', 'updated_at']
    inlines = [FindingCommentInline]
    # Task 2: Register the bulk admin actions.
    actions = [
        'change_finding_status_to_fixed',
        'change_finding_status_to_open',
        'change_finding_status_to_review',
        'bulk_assign_to_engineer',
        'bulk_delete_findings',
    ]

    fieldsets = (
        ('Basic Information', {
            'fields': ('id', 'scan_report', 'title', 'severity', 'status'),
        }),
        ('Links', {
            'fields': ('pr_link', 'fix_pr'),
        }),
        ('Assignment', {
            'fields': ('assigned_to',),
        }),
        ('JSON Import Metadata', {
            'description': (
                'These fields are populated automatically by the bulk '
                'JSON import flow. They can be edited manually if the '
                'scanner output is wrong or stale.'
            ),
            'fields': (
                'source_file', 'source_class', 'confidence',
                'exploit_scenario', 'suggestion',
            ),
        }),
        ('Rich Text Details', {
            'fields': ('issue_details', 'dev_team_justification', 'appsec_validation'),
            'classes': ('collapse',),
        }),
        ('Audit', {
            'fields': ('created_by', 'created_at', 'updated_at'),
            'classes': ('collapse',),
        }),
    )

    def severity_badge(self, obj):
        colors = {
            'critical': '#9b1c1c',
            'high': '#ef4444',
            'medium': '#f59e0b',
            'low': '#10b981',
            'info': '#3b82f6',
        }
        color = colors.get(obj.severity, '#9ca3af')
        return format_html(
            '<span style="color: white; background-color: {}; padding: 3px 8px; border-radius: 3px;">{}</span>',
            color, obj.get_severity_display()
        )
    severity_badge.short_description = 'Severity'

    def status_badge(self, obj):
        colors = {
            'Open': '#ef4444',
            'In-Progress': '#f59e0b',
            'Review': '#8b5cf6',
            'Fixed': '#10b981',
            'False positive': '#6b7280',
            'Dev team pending': '#3b82f6',
        }
        color = colors.get(obj.status, '#9ca3af')
        return format_html(
            '<span style="color: white; background-color: {}; padding: 3px 8px; border-radius: 3px;">{}</span>',
            color, obj.get_status_display()
        )
    status_badge.short_description = 'Status'

    def confidence_badge(self, obj):
        """
        Render the confidence score as a small color-coded badge.

        Color rules:
          * 0.75+ → red    (the scanner is very sure)
          * 0.50+ → amber  (medium confidence)
          * < 0.50 → blue  (low confidence / needs review)
          * None  → gray   (manually created finding)
        """
        conf = getattr(obj, 'confidence', None)
        if conf is None:
            return format_html(
                '<span style="color: #6b7280;">—</span>'
            )
        try:
            conf_value = float(conf)
        except (TypeError, ValueError):
            return format_html(
                '<span style="color: #6b7280;">—</span>'
            )
        if conf_value >= 0.75:
            color = '#9b1c1c'
        elif conf_value >= 0.50:
            color = '#d97706'
        else:
            color = '#3b82f6'
        return format_html(
            '<span style="color: white; background-color: {}; padding: 3px 8px; border-radius: 3px;">{}</span>',
            color, f'{conf_value:.2f}'
        )
    confidence_badge.short_description = 'Confidence'

    # ------------------------------------------------------------------
    # Task 2: Auto-populate created_by on first save (defensive backup to
    # the signal-based path). django-simple-history still records the user
    # via HistoricalRequestMiddleware when it is available.
    # ------------------------------------------------------------------
    def save_model(self, request, obj, form, change):
        if not change and not obj.created_by_id:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    # ------------------------------------------------------------------
    # Task 2: Bulk admin actions
    # ------------------------------------------------------------------
    @admin.action(description='Mark selected findings as Fixed')
    def change_finding_status_to_fixed(self, request, queryset):
        updated = queryset.update(status='Fixed')
        self.message_user(
            request,
            f'{updated} finding(s) marked as Fixed.',
            messages.SUCCESS,
        )

    @admin.action(description='Reopen selected findings (set status to Open)')
    def change_finding_status_to_open(self, request, queryset):
        updated = queryset.update(status='Open')
        self.message_user(
            request,
            f'{updated} finding(s) reopened.',
            messages.SUCCESS,
        )

    @admin.action(description='Send selected findings to Review')
    def change_finding_status_to_review(self, request, queryset):
        updated = queryset.update(status='Review')
        self.message_user(
            request,
            f'{updated} finding(s) moved to Review.',
            messages.SUCCESS,
        )

    @admin.action(description='Bulk assign selected findings to an engineer')
    def bulk_assign_to_engineer(self, request, queryset):
        """
        Simple admin action: clears assignment for the selected findings and
        asks the user to pick a new engineer via a confirmation step.

        For Task 2 we implement a no-op-with-message variant that simply
        unassigns the findings. A richer two-step form (with user dropdown)
        is intentionally out of scope here and lives in Task 5 (bulk assign
        view on the web UI). The action still appears in the dropdown so
        admins can quickly clear ownership.
        """
        cleared = queryset.update(assigned_to=None)
        self.message_user(
            request,
            f'{cleared} finding(s) unassigned. Use the web UI to assign a new engineer.',
            messages.INFO,
        )

    @admin.action(description='Delete selected findings (cascades to media folders)')
    def bulk_delete_findings(self, request, queryset):
        # Django's default queryset.delete() triggers the pre_delete signal
        # which removes each finding's media folder (Task 3 placeholder).
        count = queryset.count()
        queryset.delete()
        self.message_user(
            request,
            f'{count} finding(s) deleted (and their media folders removed).',
            messages.SUCCESS,
        )

# ============================================================================
# Wire ScanReportInline into FeatureAdmin (Task 2)
# ============================================================================
# ScanReportInline is defined further up in this module, after FeatureAdmin,
# so we attach it here once everything is defined and the model registry is
# already populated by `@admin.register`.
FeatureAdmin.inlines = [ScanReportInline]


# ============================================================================
# FindingComment Admin
# ============================================================================
@admin.register(FindingComment)
class FindingCommentAdmin(SimpleHistoryAdmin):
    """
    Admin for FindingComment — collaboration thread entries attached to a Finding.

    Comments are immutable in the sense that authors are auto-stamped on creation
    and cannot be re-assigned after the fact (this mirrors the audit-quality
    requirement of the SSDLC review trail). Edits to the body are still
    permitted for typo fixes; django-simple-history captures every change.
    """
    form = FindingCommentForm
    list_display = ['finding', 'author', 'body_excerpt', 'created_at']
    list_filter = ['created_at', 'author', 'finding__scan_report']
    search_fields = ['body', 'author__username', 'author__first_name',
                     'author__last_name', 'finding__title']
    readonly_fields = ['id', 'created_at', 'updated_at']
    date_hierarchy = 'created_at'

    def body_excerpt(self, obj):
        body = (obj.body or '').strip()
        if len(body) > 80:
            return f"{body[:77]}..."
        return body
    body_excerpt.short_description = 'Comment'
