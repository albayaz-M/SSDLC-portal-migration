"""
BoldDesk Sync Models logic.
Based on the existing ADOSyncSchedule pattern.

Models:
- BoldDeskSyncSchedule: Singleton config for automated sync
- BoldDeskSyncLog: History of sync runs (auto-pruned to 30 latest)
- BoldDeskAlias: Mapping configuration (JSON field in schedule)
- BoldDeskFeatureMapping: Tracks Feature <-> BoldDesk ticket relationship
"""
import uuid
from django.db import models
from django.contrib.auth.models import User
from django.utils import timezone
from django.core.exceptions import ValidationError

SYNC_INTERVAL_UNIT_CHOICES = [
    ('minutes', 'Minutes'),
    ('hours', 'Hours'),
    ('days', 'Days'),
]

ALIAS_TYPE_CHOICES = [
    ('project', 'Project Alias'),
    ('feature_type', 'Feature Type Alias'),
    ('severity', 'Severity/Priority Alias'),
]


class BoldDeskSyncSchedule(models.Model):
    """
    Singleton-style configuration for BoldDesk ticket sync.
    Stores schedule interval and alias mappings as JSON.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    is_enabled = models.BooleanField(
        default=False,
        help_text="Enable or disable the automatic BoldDesk sync"
    )
    interval_value = models.PositiveIntegerField(
        default=2,
        help_text="How often to run the sync (default: 2)"
    )
    interval_unit = models.CharField(
        max_length=10,
        choices=SYNC_INTERVAL_UNIT_CHOICES,
        default='hours',
        help_text="Interval unit (default: hours)"
    )
    last_triggered_at = models.DateTimeField(null=True, blank=True, editable=False)
    next_run_at = models.DateTimeField(null=True, blank=True, editable=False)
    
    # Alias mappings as JSON (3 types: project, feature_type, severity)
    # Structure: {
    #   "project": [{"bolddesk_value": "Platform-A", "ssdlc_value": "Platform A"}, ...],
    #   "feature_type": [...],
    #   "severity": [...]
    # }
    alias_mappings = models.JSONField(
        default=dict,
        blank=True,
        help_text="Alias mappings for project, feature_type, and severity fields (managed in admin)"
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = 'BoldDesk Sync Schedule'
        verbose_name_plural = 'BoldDesk Sync Schedules'

    def __str__(self):
        status = "Enabled" if self.is_enabled else "Disabled"
        return f"BoldDesk Sync Schedule — every {self.interval_value} {self.interval_unit} ({status})"

    def save(self, *args, **kwargs):
        if not self.pk and BoldDeskSyncSchedule.objects.exists():
            raise ValidationError("Only one BoldDesk Sync Schedule configuration is allowed.")
        super().save(*args, **kwargs)

    @property
    def interval_in_seconds(self):
        multipliers = {'minutes': 60, 'hours': 3600, 'days': 86400}
        return self.interval_value * multipliers.get(self.interval_unit, 60)

    @staticmethod
    def get_or_create_default():
        """Ensure singleton exists with defaults based on specification."""
        default_aliases = {
            'project': [
                {'bolddesk_value': 'Bold Sign', 'ssdlc_value': 'BoldSign'}
            ],
            'feature_type': [
                {'bolddesk_value': 'New Feature', 'ssdlc_value': 'Feature'},
                {'bolddesk_value': 'Feature', 'ssdlc_value': 'Feature'}
            ],
            'severity': [
                {'bolddesk_value': 'Critical', 'ssdlc_value': 'Critical'},
                {'bolddesk_value': 'High', 'ssdlc_value': 'High'},
                {'bolddesk_value': 'Normal', 'ssdlc_value': 'Medium'},
                {'bolddesk_value': 'Low', 'ssdlc_value': 'Low'}
            ]
        }
        obj, created = BoldDeskSyncSchedule.objects.get_or_create(
            defaults={
                'is_enabled': False,
                'interval_value': 2,
                'interval_unit': 'hours',
                'alias_mappings': default_aliases,
            }
        )
        return obj

class BoldDeskSyncLog(models.Model):
    """
    History of BoldDesk sync runs.
    Auto-pruned to keep only the 30 latest records.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    triggered_by = models.CharField(
        max_length=50,
        default='scheduler',
        help_text="'scheduler' for automatic runs, or username for manual triggers"
    )
    started_at = models.DateTimeField(default=timezone.now)
    finished_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=20, 
        choices=[
            ('running', 'Running'),
            ('success', 'Success'),
            ('failed', 'Failed'),
        ], 
        default='running'
    )
    tickets_processed = models.IntegerField(default=0)
    features_created = models.IntegerField(default=0)
    errors = models.IntegerField(default=0)
    message = models.TextField(blank=True, help_text="Error message or summary")

    class Meta:
        verbose_name = 'BoldDesk Sync Log'
        verbose_name_plural = 'BoldDesk Sync Logs'
        ordering = ['-started_at']

    def __str__(self):
        return f"Sync at {self.started_at.strftime('%Y-%m-%d %H:%M:%S')} - {self.get_status_display()}"

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        # Auto-prune to keep only 30 latest records
        if self.status != 'running':
            ids_to_keep = (
                BoldDeskSyncLog.objects.order_by('-started_at')
                .values_list('id', flat=True)[:30]
            )
            BoldDeskSyncLog.objects.exclude(id__in=list(ids_to_keep)).delete()


class BoldDeskFeatureMapping(models.Model):
    """
    Tracks the relationship between SSDLC Features and BoldDesk tickets.
    Used for bi-directional sync and reference.
    """
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    feature = models.OneToOneField(
        'core.Feature',
        on_delete=models.CASCADE,
        related_name='bolddesk_mapping'
    )
    bolddesk_ticket_id = models.CharField(
        max_length=100,
        unique=True,
        help_text="BoldDesk ticket ID (e.g., 2203433)"
    )
    bolddesk_ticket_url = models.URLField(
        help_text="Full URL to the BoldDesk ticket"
    )
    created_at = models.DateTimeField(auto_now_add=True)
    synced_at = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Last time bi-directional sync occurred"
    )
    is_synced_back = models.BooleanField(
        default=False,
        help_text="Flag to indicate if the 'in_progress' status was successfully synced back to BoldDesk"
    )

    class Meta:
        verbose_name = 'BoldDesk Feature Mapping'
        verbose_name_plural = 'BoldDesk Feature Mappings'
        ordering = ['-created_at']

    def __str__(self):
        return f"Feature: {self.feature.name} ← Ticket: {self.bolddesk_ticket_id}"
