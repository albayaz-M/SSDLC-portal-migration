"""
Views and ViewSets for core app API
Handles HTTP requests and responses
"""

from rest_framework import viewsets, status, permissions
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import SearchFilter, OrderingFilter

from .models import Team, UserProfile, SDLCPhase, Project, Release, Feature, Review, Document, AuditLog
from .models import normalize_release_version
from .models import ScanReport, Finding
from .serializers import (
    UserSerializer, UserProfileSerializer, TeamSerializer, SDLCPhaseSerializer,
    ProjectSerializer, ReleaseSerializer, FeatureSerializer, ReviewSerializer, DocumentSerializer,
    AuditLogSerializer
)


# ============================================================================
# Current User View
# ============================================================================
class CurrentUserView(APIView):
    """
    Get information about the currently authenticated user
    """
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        serializer = UserProfileSerializer(request.user.profile)
        return Response(serializer.data)


# ============================================================================
# Team ViewSet
# ============================================================================
class TeamViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing teams
    """
    queryset = Team.objects.filter(is_active=True)
    serializer_class = TeamSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['name', 'description', 'role_description']
    ordering_fields = ['name', 'created_at']
    ordering = ['name']

    @action(detail=True, methods=['get'])
    def members(self, request, pk=None):
        """Get all members of a team"""
        team = self.get_object()
        members = team.members.filter(is_active=True)
        serializer = UserProfileSerializer(members, many=True)
        return Response(serializer.data)


# ============================================================================
# User ViewSet
# ============================================================================
class UserViewSet(viewsets.ReadOnlyModelViewSet):
    """
    ViewSet for viewing users and their profiles
    """
    queryset = User.objects.filter(is_active=True)
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [SearchFilter, OrderingFilter]
    search_fields = ['username', 'email', 'first_name', 'last_name']
    ordering_fields = ['username', 'email']
    ordering = ['username']

    @action(detail=False, methods=['get'])
    def profiles(self, request):
        """Get all user profiles with roles"""
        profiles = UserProfile.objects.filter(is_active=True)
        serializer = UserProfileSerializer(profiles, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def profile(self, request, pk=None):
        """Get profile for a specific user"""
        user = self.get_object()
        profile = get_object_or_404(UserProfile, user=user)
        serializer = UserProfileSerializer(profile)
        return Response(serializer.data)


# ============================================================================
# SDLC Phase ViewSet
# ============================================================================
class SDLCPhaseViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing SDLC phases
    """
    queryset = SDLCPhase.objects.filter(is_active=True).order_by('order_index')
    serializer_class = SDLCPhaseSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [OrderingFilter]
    ordering_fields = ['order_index', 'name', 'created_at']
    ordering = ['order_index']


# ============================================================================
# Project ViewSet
# ============================================================================
class ProjectViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing projects
    """
    queryset = Project.objects.filter(is_active=True)
    serializer_class = ProjectSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['product_type', 'owner']
    search_fields = ['name', 'description']
    ordering_fields = ['name', 'created_at', 'updated_at']
    ordering = ['-created_at']

    @action(detail=True, methods=['get'])
    def features(self, request, pk=None):
        """Get all features for a project"""
        project = self.get_object()
        features = project.features.filter(is_active=True)
        serializer = FeatureSerializer(features, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def releases(self, request, pk=None):
        """Get all releases for a project"""
        project = self.get_object()
        releases = project.releases.filter(is_active=True)
        serializer = ReleaseSerializer(releases, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def ssdlc_status(self, request, pk=None):
        """Get SSDLC completion status for a project"""
        project = self.get_object()
        features = project.features.filter(is_active=True)
        
        status_data = {
            'project_id': str(project.id),
            'project_name': project.name,
            'total_features': features.count(),
            'features_status': []
        }
        
        for feature in features:
            reviews = feature.reviews.filter(is_active=True)
            approved_count = reviews.filter(status='approved').count()
            total_reviews = reviews.count()
            
            status_data['features_status'].append({
                'feature_id': str(feature.id),
                'feature_name': feature.name,
                'approved_reviews': approved_count,
                'total_reviews': total_reviews,
                'completion_percentage': (approved_count / total_reviews * 100) if total_reviews > 0 else 0
            })
        
        return Response(status_data)


# ============================================================================
# Release ViewSet
# ============================================================================
class ReleaseViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing releases
    """
    queryset = Release.objects.filter(is_active=True)
    serializer_class = ReleaseSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['project', 'category', 'lifecycle']
    # Also search ``version_normalized`` so that searching for
    # ``16.1`` finds releases stored as ``V16.1`` / ``vv16.1`` /
    # ``version16.1``.
    search_fields = ['version', 'version_normalized']
    ordering_fields = ['version', 'planned_release_date']
    ordering = ['-planned_release_date']

    def get_queryset(self):
        """
        When a ``version=`` query param is supplied, return the
        release whose normalized version matches the supplied value
        (in addition to the normal queryset). This lets the
        feature-create modal reliably resolve ``V16.1`` and ``16.1``
        to the same release record.
        """
        qs = super().get_queryset()
        version_param = self.request.query_params.get('version')
        if version_param:
            normalized = normalize_release_version(version_param)
            if normalized:
                qs = qs.filter(version_normalized=normalized)
        return qs


# ============================================================================
# Feature ViewSet
# ============================================================================
class FeatureViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing features
    """
    queryset = Feature.objects.filter(is_active=True)
    serializer_class = FeatureSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['project', 'status', 'release']
    search_fields = ['name', 'description', 'project__name', 'release__version']
    ordering_fields = ['name', 'status', 'created_at']
    ordering = ['-created_at']

    @action(detail=True, methods=['get'])
    def reviews(self, request, pk=None):
        """Get all reviews for a feature"""
        feature = self.get_object()
        reviews = feature.reviews.filter(is_active=True)
        serializer = ReviewSerializer(reviews, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def review_matrix(self, request, pk=None):
        """Get SSDLC review matrix (Team x Phase) for a feature"""
        feature = self.get_object()
        reviews = feature.reviews.filter(is_active=True)
        
        # Create matrix data
        matrix_data = {
            'feature_id': str(feature.id),
            'feature_name': feature.name,
            'reviews': []
        }
        
        for review in reviews:
            matrix_data['reviews'].append({
                'team_name': review.team.name,
                'phase_name': review.sdlc_phase.name,
                'status': review.status,
                'review_id': str(review.id)
            })
        
        return Response(matrix_data)

    @action(detail=True, methods=['get'])
    def documents(self, request, pk=None):
        """Get all documents for a feature"""
        feature = self.get_object()
        documents = feature.documents.filter(is_active=True)
        serializer = DocumentSerializer(documents, many=True)
        return Response(serializer.data)


# ============================================================================
# Review ViewSet
# ============================================================================
class ReviewViewSet(viewsets.ModelViewSet):
    """
    ViewSet for managing SSDLC reviews
    """
    queryset = Review.objects.filter(is_active=True)
    serializer_class = ReviewSerializer
    permission_classes = [permissions.IsAuthenticated]
    filter_backends = [DjangoFilterBackend, SearchFilter, OrderingFilter]
    filterset_fields = ['feature', 'team', 'sdlc_phase', 'status', 'assigned_to']
    search_fields = ['feature__name', 'team__name', 'comments']
    ordering_fields = ['created_at', 'updated_at', 'status']
    ordering = ['-created_at']

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        # Update assigned_by if assigned_to is changed
        try:
            instance = self.get_object()
            new_assigned_to = serializer.validated_data.get('assigned_to')
            if new_assigned_to and new_assigned_to != instance.assigned_to:
                serializer.save(assigned_by=self.request.user, assigned_by_at=timezone.now())
                return
        except:
            pass
        serializer.save()

    @action(detail=True, methods=['patch'])
    def change_status(self, request, pk=None):
        """Change review status with validation"""
        review = self.get_object()
        new_status = request.data.get('status')
        
        # Validate status transitions
        valid_transitions = {
            'open': ['started'],
            'started': ['in_progress'],
            'in_progress': ['approved', 'declined'],
            'declined': ['in_progress'],
            'approved': [],
        }
        
        if new_status not in valid_transitions.get(review.status, []):
            return Response(
                {'error': f'Invalid transition from {review.status} to {new_status}'},
                status=status.HTTP_400_BAD_REQUEST
            )
        
        # Validation for approval/closure
        if new_status in ['approved', 'closed']:
            if not review.result_summary.strip():
                return Response(
                    {'error': 'Result summary is required for approval/closure'},
                    status=status.HTTP_400_BAD_REQUEST
                )
        
        review.status = new_status
        if new_status == 'started':
            review.started_at = review.started_at or timezone.now()
        elif new_status in ['approved', 'declined', 'closed']:
            review.completed_at = timezone.now()
        if new_status in ['approved', 'closed']:
            review.approved_at = timezone.now()
            review.approved_by = request.user
        
        review.save()
        serializer = self.get_serializer(review)
        return Response(serializer.data)

    @action(detail=True, methods=['get'])
    def documents(self, request, pk=None):
        """Get all documents for a review"""
        review = self.get_object()
        documents = review.documents.filter(is_active=True)
        serializer = DocumentSerializer(documents, many=True)
        return Response(serializer.data)


# Imports needed for the views
from django.utils import timezone
from django.db.models import Count, Sum, Avg, Max, Min, Q
from .serializers import EngineerMetricsSerializer, PendingReviewSerializer


# ============================================================================
# Engineers Metrics ViewSet
# ============================================================================
class EngineersMetricsViewSet(viewsets.ViewSet):
    """
    ViewSet for engineer/reviewer performance metrics
    Provides aggregated metrics for individual reviewers
    """
    permission_classes = [permissions.IsAuthenticated]

    def list(self, request):
        """
        Get metrics for all engineers or filtered by team/date range
        Query parameters:
        - team_id: Filter by team UUID
        - date_from: Start date (YYYY-MM-DD)
        - date_to: End date (YYYY-MM-DD)
        - engineer_id: Specific engineer ID
        """
        # Get filter parameters
        team_id = request.query_params.get('team_id')
        engineer_id = request.query_params.get('engineer_id')
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        # Start with all active engineers
        users = User.objects.filter(is_active=True)

        # Filter by team if provided
        if team_id:
            users = users.filter(profile__team_id=team_id, profile__is_active=True)

        # Filter by specific engineer if provided
        if engineer_id:
            users = users.filter(id=engineer_id)

        # Build engineers metrics
        engineers_data = []
        for user in users:
            # Get reviews assigned to this engineer
            reviews = Review.objects.filter(assigned_to=user, is_active=True)

            # Apply date filters
            if date_from:
                from datetime import datetime
                start_date = datetime.strptime(date_from, '%Y-%m-%d')
                reviews = reviews.filter(assigned_by_at__gte=start_date)

            if date_to:
                from datetime import datetime
                end_date = datetime.strptime(date_to, '%Y-%m-%d')
                reviews = reviews.filter(assigned_by_at__lte=end_date)

            # Calculate metrics
            total_assigned = reviews.count()
            total_closed = reviews.filter(status__in=['approved', 'declined', 'closed']).count()
            pending_not_closed = reviews.exclude(status__in=['approved', 'declined', 'closed']).count()

            # Status breakdown
            status_breakdown = reviews.values('status').annotate(count=Count('id'))
            status_dict = {item['status']: item['count'] for item in status_breakdown}

            # Time-based metrics (from ADO)
            time_metrics = reviews.filter(
                total_time_spent__isnull=False,
                total_time_spent__gt=0
            ).aggregate(
                max_time=Max('total_time_spent'),
                min_time=Min('total_time_spent'),
                avg_time=Avg('total_time_spent'),
                total_time=Sum('total_time_spent')
            )

            # Get user profile for team and role info
            profile = getattr(user, 'profile', None)

            # Calculate completion rate and pending percentage
            completion_rate = (total_closed / total_assigned * 100) if total_assigned > 0 else 0
            pending_percentage = (pending_not_closed / total_assigned * 100) if total_assigned > 0 else 0

            engineer_metric = {
                'user_id': user.id,
                'username': user.username,
                'full_name': user.get_full_name() or user.username,
                'email': user.email,
                'team_id': profile.team_id if profile and profile.team else None,
                'team_name': profile.team.name if profile and profile.team else None,
                'role': profile.get_role_display() if profile else 'N/A',
                'total_assigned': total_assigned,
                'total_closed': total_closed,
                'pending_not_closed': pending_not_closed,
                'open_count': status_dict.get('open', 0),
                'started_count': status_dict.get('started', 0),
                'in_progress_count': status_dict.get('in_progress', 0),
                'approved_count': status_dict.get('approved', 0),
                'declined_count': status_dict.get('declined', 0),
                'max_time_hours': float(time_metrics['max_time']) if time_metrics['max_time'] else None,
                'min_time_hours': float(time_metrics['min_time']) if time_metrics['min_time'] else None,
                'avg_time_hours': float(time_metrics['avg_time']) if time_metrics['avg_time'] else None,
                'total_time_hours': float(time_metrics['total_time']) if time_metrics['total_time'] else None,
                'completion_rate': round(completion_rate, 2),
                'pending_percentage': round(pending_percentage, 2),
            }
            engineers_data.append(engineer_metric)

        # Sort by full_name
        engineers_data.sort(key=lambda x: x['full_name'])

        serializer = EngineerMetricsSerializer(engineers_data, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def pending_reviews(self, request):
        """
        Get all pending reviews (not closed) with engineer information
        Query parameters:
        - team_id: Filter by team
        - engineer_id: Filter by engineer
        - days_threshold: Show reviews assigned more than X days ago
        """
        # Get filter parameters
        team_id = request.query_params.get('team_id')
        engineer_id = request.query_params.get('engineer_id')
        days_threshold = request.query_params.get('days_threshold')

        # Get pending reviews
        pending_reviews = Review.objects.filter(
            is_active=True
        ).exclude(
            status__in=['approved', 'declined', 'closed']
        ).select_related('assigned_to', 'feature', 'team', 'sdlc_phase')

        # Apply filters
        if team_id:
            pending_reviews = pending_reviews.filter(team_id=team_id)

        if engineer_id:
            pending_reviews = pending_reviews.filter(assigned_to_id=engineer_id)

        if days_threshold:
            from django.utils import timezone
            from datetime import timedelta
            threshold_date = timezone.now() - timedelta(days=int(days_threshold))
            pending_reviews = pending_reviews.filter(assigned_by_at__lte=threshold_date)

        # Order by assigned date (oldest first)
        pending_reviews = pending_reviews.order_by('assigned_by_at')

        serializer = PendingReviewSerializer(pending_reviews, many=True)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def engineer_detail(self, request):
        """
        Get detailed metrics for a specific engineer
        Query parameters:
        - engineer_id: Engineer user ID (required)
        - date_from: Start date
        - date_to: End date
        """
        engineer_id = request.query_params.get('engineer_id')
        if not engineer_id:
            return Response(
                {'error': 'engineer_id parameter is required'},
                status=status.HTTP_400_BAD_REQUEST
            )

        user = get_object_or_404(User, id=engineer_id, is_active=True)

        # Get the engineer's metrics
        reviews = Review.objects.filter(assigned_to=user, is_active=True)

        # Apply date filters if provided
        date_from = request.query_params.get('date_from')
        date_to = request.query_params.get('date_to')

        if date_from:
            from datetime import datetime
            start_date = datetime.strptime(date_from, '%Y-%m-%d')
            reviews = reviews.filter(assigned_by_at__gte=start_date)

        if date_to:
            from datetime import datetime
            end_date = datetime.strptime(date_to, '%Y-%m-%d')
            reviews = reviews.filter(assigned_by_at__lte=end_date)

        # Calculate all metrics
        total_assigned = reviews.count()
        total_closed = reviews.filter(status__in=['approved', 'declined', 'closed']).count()
        pending_not_closed = reviews.exclude(status__in=['approved', 'declined', 'closed']).count()

        status_breakdown = reviews.values('status').annotate(count=Count('id'))
        status_dict = {item['status']: item['count'] for item in status_breakdown}

        time_metrics = reviews.filter(
            total_time_spent__isnull=False,
            total_time_spent__gt=0
        ).aggregate(
            max_time=Max('total_time_spent'),
            min_time=Min('total_time_spent'),
            avg_time=Avg('total_time_spent'),
            total_time=Sum('total_time_spent')
        )

        profile = getattr(user, 'profile', None)

        completion_rate = (total_closed / total_assigned * 100) if total_assigned > 0 else 0
        pending_percentage = (pending_not_closed / total_assigned * 100) if total_assigned > 0 else 0

        engineer_data = {
            'user_id': user.id,
            'username': user.username,
            'full_name': user.get_full_name() or user.username,
            'email': user.email,
            'team_id': profile.team_id if profile and profile.team else None,
            'team_name': profile.team.name if profile and profile.team else None,
            'role': profile.get_role_display() if profile else 'N/A',
            'total_assigned': total_assigned,
            'total_closed': total_closed,
            'pending_not_closed': pending_not_closed,
            'open_count': status_dict.get('open', 0),
            'started_count': status_dict.get('started', 0),
            'in_progress_count': status_dict.get('in_progress', 0),
            'approved_count': status_dict.get('approved', 0),
            'declined_count': status_dict.get('declined', 0),
            'max_time_hours': float(time_metrics['max_time']) if time_metrics['max_time'] else None,
            'min_time_hours': float(time_metrics['min_time']) if time_metrics['min_time'] else None,
            'avg_time_hours': float(time_metrics['avg_time']) if time_metrics['avg_time'] else None,
            'total_time_hours': float(time_metrics['total_time']) if time_metrics['total_time'] else None,
            'completion_rate': round(completion_rate, 2),
            'pending_percentage': round(pending_percentage, 2),
        }

        serializer = EngineerMetricsSerializer(engineer_data)
        return Response(serializer.data)


# ============================================================================
# BoldDesk Sync Manual Trigger View
# ============================================================================
class BoldDeskSyncRunNowView(APIView):
    """
    AJAX endpoint to manually trigger BoldDesk sync (Run Now).
    Executes the sync job immediately in a background thread without blocking the response.
    """
    permission_classes = [permissions.IsAdminUser]  # Only admins can trigger

    def post(self, request):
        """
        Trigger an immediate BoldDesk sync run.
        
        Returns:
            - success: True if sync was queued, False if it failed
            - message: Human-readable status message
            - log_id: UUID of the sync log entry (for tracking)
        """
        import logging
        import threading
        from core.services.bolddesk_sync import execute_bolddesk_sync
        from django.contrib.auth.models import User

        logger = logging.getLogger(__name__)
        
        try:
            # Get username for logging
            username = request.user.username if request.user else 'anonymous'
            
            # Queue the sync to run in a background thread (non-blocking)
            def run_sync():
                logger.info(f"[BoldDesk] Manual sync triggered by user: {username}")
                log = execute_bolddesk_sync(triggered_by=username)
                logger.info(
                    f"[BoldDesk] Manual sync completed: {log.features_created} features created, "
                    f"{log.errors} errors — status: {log.status}"
                )
            
            thread = threading.Thread(target=run_sync, daemon=True)
            thread.start()
            
            return Response({
                'success': True,
                'message': 'BoldDesk sync started in background. Check sync logs for progress.',
                'status': 'queued'
            }, status=status.HTTP_202_ACCEPTED)
            
        except Exception as exc:
            logger.error(f"[BoldDesk] Failed to trigger manual sync: {str(exc)}")
            return Response({
                'success': False,
                'message': f'Failed to start BoldDesk sync: {str(exc)}',
                'status': 'error'
            }, status=status.HTTP_400_BAD_REQUEST)


# ============================================================================
# Scan Reports / Findings — Image Upload API (Task 3)
# ============================================================================
class FindingImageUploadView(APIView):
    """
    Upload an image (clipboard paste / drag-drop) for a specific Finding.

    Endpoint: ``POST /api/findings/{finding_uuid}/upload-image/``

    Request:
        - multipart/form-data
        - field ``image``: the image file
        - optional field ``description``: short label appended to the filename

    Response (201 Created):
        {
            "success": true,
            "url": "/media/findings/<feature>/<report>/<finding>/images/2026_...png"
        }

    Error responses:
        - 400 Bad Request  — missing file or invalid extension
        - 404 Not Found    — Finding UUID doesn't exist
        - 403 Forbidden    — anonymous user
        - 500 Server Error — unexpected storage failure
    """

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, finding_uuid):
        from core.utils.media_handler import validate_image_file, upload_finding_image

        # Resolve the Finding first so we can resolve parent UUIDs.
        finding = get_object_or_404(Finding, pk=finding_uuid)

        image_file = request.FILES.get('image')
        if image_file is None:
            return Response(
                {'success': False, 'message': 'No image file supplied.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not validate_image_file(image_file):
            return Response(
                {'success': False, 'message': 'Invalid file type.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        description = request.data.get('description', '') or ''
        feature_uuid = finding.feature_uuid
        scan_report_uuid = finding.scan_report_uuid

        try:
            url = upload_finding_image(
                finding_uuid=str(finding.id),
                feature_uuid=feature_uuid,
                scan_report_uuid=scan_report_uuid,
                image_file=image_file,
                description=description,
            )
        except ValueError as ve:
            return Response(
                {'success': False, 'message': str(ve)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).exception(
                "Finding image upload failed for %s", finding_uuid
            )
            return Response(
                {'success': False, 'message': f'Upload failed: {str(exc)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response(
            {'success': True, 'url': url},
            status=status.HTTP_201_CREATED,
        )


class StagedFindingImageUploadView(APIView):
    """
    Upload an image for a Finding that has NOT been saved yet.

    The image is written to a per-user staging area keyed by
    ``scan_report_uuid``. The returned URL is a ``/media/findings/_staging/...``
    URL which is rewritten to the permanent URL when the Finding form is
    finally submitted (see :func:`core.utils.media_handler.move_staged_to_finding`).

    Endpoint: ``POST /api/findings/stage-image/``

    Request:
        - multipart/form-data
        - field ``image``: the image file
        - field ``scan_report_uuid`` (required): the parent ScanReport UUID
        - optional field ``description``: short label appended to the filename

    Response (201 Created):
        {
            "success": true,
            "url": "/media/findings/_staging/12/<scan_report_uuid>/images/2026_...png"
        }

    Error responses:
        - 400 Bad Request  — missing file / scan_report_uuid / invalid extension
        - 403 Forbidden    — anonymous user
        - 500 Server Error — unexpected storage failure
    """

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        from core.utils.media_handler import (
            upload_staged_finding_image,
            validate_image_file,
        )

        image_file = request.FILES.get('image')
        if image_file is None:
            return Response(
                {'success': False, 'message': 'No image file supplied.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not validate_image_file(image_file):
            return Response(
                {'success': False, 'message': 'Invalid file type.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        scan_report_uuid = (
            request.data.get('scan_report_uuid')
            or request.data.get('staging_id')
            or ''
        ).strip()
        if not scan_report_uuid:
            return Response(
                {'success': False, 'message': 'scan_report_uuid is required.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Validate the ScanReport exists so we never let users write to
        # arbitrary staging paths.
        if not ScanReport.objects.filter(pk=scan_report_uuid).exists():
            return Response(
                {'success': False, 'message': 'ScanReport not found.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        description = request.data.get('description', '') or ''

        try:
            url = upload_staged_finding_image(
                user_id=request.user.id,
                staging_id=scan_report_uuid,
                image_file=image_file,
                description=description,
            )
        except ValueError as ve:
            return Response(
                {'success': False, 'message': str(ve)},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except Exception as exc:
            import logging
            logging.getLogger(__name__).exception(
                "Staged finding image upload failed for user %s", request.user.id
            )
            return Response(
                {'success': False, 'message': f'Upload failed: {str(exc)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return Response(
            {'success': True, 'url': url, 'staging_id': scan_report_uuid},
            status=status.HTTP_201_CREATED,
        )