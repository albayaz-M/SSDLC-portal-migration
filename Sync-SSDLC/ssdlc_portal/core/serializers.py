"""
Serializers for core app models
Converts model instances to/from JSON
"""

from rest_framework import serializers
from django.contrib.auth.models import User
from .models import (
    Team, UserProfile, SDLCPhase, Project, Release, Feature,
    Review, Document, AuditLog
)


# ============================================================================
# User and UserProfile Serializers
# ============================================================================
class UserSerializer(serializers.ModelSerializer):
    """Serializer for Django User model"""
    full_name = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'username', 'email', 'first_name', 'last_name', 'full_name', 'is_active']
        read_only_fields = ['id']

    def get_full_name(self, obj):
        return obj.get_full_name() or obj.username


class UserProfileSerializer(serializers.ModelSerializer):
    """Serializer for UserProfile model"""
    user = UserSerializer(read_only=True)
    user_id = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), write_only=True)
    role_display = serializers.CharField(source='get_role_display', read_only=True)
    team_name = serializers.CharField(source='team.name', read_only=True)

    class Meta:
        model = UserProfile
        fields = ['id', 'user', 'user_id', 'role', 'role_display', 'team', 'team_name', 'is_active', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


# ============================================================================
# Team Serializer
# ============================================================================
class TeamSerializer(serializers.ModelSerializer):
    """Serializer for Team model"""
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Team
        fields = ['id', 'name', 'description', 'strength', 'role_description', 'is_active', 'member_count', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_member_count(self, obj):
        return obj.members.filter(is_active=True).count()


# ============================================================================
# SDLC Phase Serializer
# ============================================================================
class SDLCPhaseSerializer(serializers.ModelSerializer):
    """Serializer for SDLCPhase model"""

    class Meta:
        model = SDLCPhase
        fields = ['id', 'name', 'order_index', 'description', 'is_active', 'created_at', 'updated_at']
        read_only_fields = ['id', 'created_at', 'updated_at']


# ============================================================================
# Project Serializer
# ============================================================================
class ProjectSerializer(serializers.ModelSerializer):
    """Serializer for Project model"""
    owner = UserSerializer(read_only=True)
    owner_id = serializers.PrimaryKeyRelatedField(queryset=User.objects.all(), write_only=True, required=False)
    product_type_display = serializers.CharField(source='get_product_type_display', read_only=True)
    feature_count = serializers.SerializerMethodField()
    urls_list = serializers.SerializerMethodField()

    class Meta:
        model = Project
        fields = [
            'id', 'name', 'product_type', 'product_type_display', 'description',
            'urls', 'urls_list', 'owner', 'owner_id', 'is_active',
            'feature_count', 'created_at', 'updated_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_feature_count(self, obj):
        return obj.features.filter(is_active=True).count()

    def get_urls_list(self, obj):
        return obj.get_urls_list()


# ============================================================================
# Release Serializer
# ============================================================================
class ReleaseSerializer(serializers.ModelSerializer):
    """Serializer for Release model"""
    category_display = serializers.CharField(source='get_category_display', read_only=True)
    lifecycle_display = serializers.CharField(source='get_lifecycle_display', read_only=True)

    class Meta:
        model = Release
        fields = [
            'id', 'project', 'version', 'version_normalized',
            'planned_release_date', 'is_active',
            'category', 'category_display',
            'lifecycle', 'lifecycle_display',
            'lifecycle_confirmed_closed',
            'created_at',
        ]
        read_only_fields = [
            'id', 'created_at', 'version_normalized',
            'lifecycle', 'lifecycle_display', 'lifecycle_confirmed_closed',
        ]


# ============================================================================
# Feature Serializer
# ============================================================================
class FeatureSerializer(serializers.ModelSerializer):
    """Serializer for Feature model"""
    project_name = serializers.CharField(source='project.name', read_only=True)
    release_version = serializers.CharField(source='release.version', read_only=True, allow_null=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    release_type_display = serializers.CharField(source='get_release_type_display', read_only=True)
    app_type_display = serializers.CharField(source='get_app_type_display', read_only=True)
    review_count = serializers.SerializerMethodField()

    class Meta:
        model = Feature
        fields = [
            'id', 'project', 'project_name', 'release', 'release_version', 'name', 'description', 'status',
            'status_display', 'planned_start_date', 'planned_release_date',
            'is_active', 'review_count', 'created_at', 'updated_at',
            # NEW: BoldDesk custom field mirrors
            'release_type', 'release_type_display',
            'app_type', 'app_type_display',
            'type_of_change',
        ]
        read_only_fields = ['id', 'created_at', 'updated_at']

    def get_review_count(self, obj):
        return obj.reviews.filter(is_active=True).count()


# ============================================================================
# Review Serializer
# ============================================================================
class ReviewSerializer(serializers.ModelSerializer):
    """Serializer for Review model"""
    feature_name = serializers.CharField(source='feature.name', read_only=True)
    team_name = serializers.CharField(source='team.name', read_only=True)
    phase_name = serializers.CharField(source='sdlc_phase.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    created_by_name = serializers.CharField(source='created_by.get_full_name', read_only=True)
    assigned_to_name = serializers.CharField(source='assigned_to.get_full_name', read_only=True, allow_null=True)
    assigned_by_name = serializers.CharField(source='assigned_by.get_full_name', read_only=True, allow_null=True)
    assigned_by_email = serializers.CharField(source='assigned_by.email', read_only=True, allow_null=True)
    approved_by_name = serializers.CharField(source='approved_by.get_full_name', read_only=True, allow_null=True)

    class Meta:
        model = Review
        fields = [
            'id', 'feature', 'feature_name', 'team', 'team_name',
            'sdlc_phase', 'phase_name', 'input_details', 'result_summary',
            'status', 'status_display', 'comments', 'created_by', 'created_by_name',
            'assigned_to', 'assigned_to_name', 'assigned_by', 'assigned_by_name', 'assigned_by_email', 'assigned_by_at', 'approved_by', 'approved_by_name',
            'is_active',
            'created_at', 'updated_at', 'started_at', 'completed_at', 'approved_at'
        ]
        read_only_fields = ['id', 'created_at', 'updated_at', 'started_at', 'completed_at', 'approved_at', 'approved_by']


# ============================================================================
# Document Serializer
# ============================================================================
class DocumentSerializer(serializers.ModelSerializer):
    """Serializer for Document model"""
    uploaded_by_name = serializers.CharField(source='uploaded_by.get_full_name', read_only=True)
    document_type_display = serializers.CharField(source='get_document_type_display', read_only=True)

    class Meta:
        model = Document
        fields = [
            'id', 'feature', 'review', 'document_type', 'document_type_display',
            'file_name', 'file_path', 'file_url', 'uploaded_by', 'uploaded_by_name',
            'version', 'is_active', 'uploaded_at'
        ]
        read_only_fields = ['id', 'uploaded_at']


# ============================================================================
# Audit Log Serializer (Read-only)
# ============================================================================
class AuditLogSerializer(serializers.ModelSerializer):
    """Serializer for AuditLog model"""
    performed_by_name = serializers.CharField(source='performed_by.get_full_name', read_only=True)
    action_display = serializers.CharField(source='get_action_display', read_only=True)

    class Meta:
        model = AuditLog
        fields = [
            'id', 'entity_type', 'entity_id', 'action', 'action_display',
            'previous_value', 'new_value', 'performed_by', 'performed_by_name',
            'performed_at', 'ip_address'
        ]
        read_only_fields = ['id', 'entity_type', 'entity_id', 'action', 'previous_value', 'new_value', 'performed_by', 'performed_at', 'ip_address']


# ============================================================================
# Engineers Metrics Serializers
# ============================================================================
class EngineerMetricsSerializer(serializers.Serializer):
    """Serializer for individual engineer metrics"""
    user_id = serializers.IntegerField()
    username = serializers.CharField()
    full_name = serializers.CharField()
    email = serializers.EmailField()
    team_id = serializers.UUIDField(allow_null=True)
    team_name = serializers.CharField(allow_null=True)
    role = serializers.CharField()
    
    # Count-based metrics
    total_assigned = serializers.IntegerField()
    total_closed = serializers.IntegerField()
    pending_not_closed = serializers.IntegerField()
    
    # Status breakdown
    open_count = serializers.IntegerField()
    started_count = serializers.IntegerField()
    in_progress_count = serializers.IntegerField()
    approved_count = serializers.IntegerField()
    declined_count = serializers.IntegerField()
    
    # Time-based metrics (from ADO)
    max_time_hours = serializers.FloatField(allow_null=True)
    min_time_hours = serializers.FloatField(allow_null=True)
    avg_time_hours = serializers.FloatField(allow_null=True)
    total_time_hours = serializers.FloatField(allow_null=True)
    
    # Calculated metrics
    completion_rate = serializers.FloatField()
    pending_percentage = serializers.FloatField()


class PendingReviewSerializer(serializers.ModelSerializer):
    """Serializer for pending reviews (not closed)"""
    assigned_to_name = serializers.CharField(source='assigned_to.get_full_name', read_only=True, allow_null=True)
    feature_name = serializers.CharField(source='feature.name', read_only=True)
    team_name = serializers.CharField(source='team.name', read_only=True)
    phase_name = serializers.CharField(source='sdlc_phase.name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    days_assigned = serializers.SerializerMethodField()

    class Meta:
        model = Review
        fields = [
            'id', 'assigned_to', 'assigned_to_name', 'feature', 'feature_name',
            'team', 'team_name', 'sdlc_phase', 'phase_name', 'status', 
            'status_display', 'assigned_by_at', 'days_assigned', 'ado_url'
        ]
        read_only_fields = fields

    def get_days_assigned(self, obj):
        """Calculate days since assigned"""
        from django.utils import timezone
        if obj.assigned_by_at:
            delta = timezone.now() - obj.assigned_by_at
            return delta.days
        return 0
