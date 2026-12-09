# Engineers/Users Metrics Page - Implementation Guide

**Document Version:** 1.0  
**Date:** March 18, 2026  
**Target Level:** SSDLC Portal Level 2 Enhancement  
**Status:** READY FOR DEVELOPMENT

---

## 1. Pre-Implementation Checklist

### 1.1 Code Review Requirements
- [ ] Review specification document: `ENGINEERS_METRICS_PAGE_SPECIFICATION.md`
- [ ] Review design mockups: `ENGINEERS_PAGE_DESIGN_MOCKUPS.md`
- [ ] Verify ADO integration requirements (Section 7 of spec)
- [ ] Confirm time-tracking fields in Review model
- [ ] Check existing database indexes

### 1.2 Database Preparation
```sql
-- Run these migrations BEFORE implementation
-- (Add to Django migrations if not present)

-- Index for performance optimization
CREATE INDEX IF NOT EXISTS idx_review_assigned_to_status 
ON core_review(assigned_to_id, status);

CREATE INDEX IF NOT EXISTS idx_review_created_at 
ON core_review(created_at);

CREATE INDEX IF NOT EXISTS idx_review_team 
ON core_review(team_id);

CREATE INDEX IF NOT EXISTS idx_review_total_time_spent 
ON core_review(total_time_spent);
```

---

## 2. Backend Implementation Steps

### Phase 1: Database & Models

#### Step 1.1: Verify Review Model Fields
```python
# File: core/models.py
# Verify these fields exist in Review model:

# Time tracking fields (for ADO integration)
- total_time_spent        # DecimalField - from ADO
- ado_url                 # URLField - link to ADO task
- assigned_to             # ForeignKey(User) - reviewer
- assigned_by             # ForeignKey(User) - assigner
- assigned_by_at          # DateTimeField - when assigned
- started_at              # DateTimeField - review start
- completed_at            # DateTimeField - review completion
- created_at              # DateTimeField - review creation

# Status field
- status                  # CharField - current state
  # Required choices: open, started, in_progress, approved, declined, review, closed
```

**Action Items:**
- [ ] Verify all fields exist in `core/models.py`
- [ ] If any field is missing, add migration
- [ ] Run: `python manage.py makemigrations`
- [ ] Run: `python manage.py migrate`

#### Step 1.2: Create Database Indexes
```bash
# Run in Django shell or via migration

from django.db import connection
with connection.cursor() as cursor:
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS idx_review_assigned_to_status 
        ON core_review(assigned_to_id, status)
    """)
```

**Action Items:**
- [ ] Create index migration or run SQL directly
- [ ] Verify indexes exist: `\d core_review` (PostgreSQL)

---

### Phase 2: API Backend

#### Step 2.1: Create Serializers
```python
# File: core/serializers.py

# Add these new serializers:

class StatusBreakdownSerializer(serializers.Serializer):
    """Count of reviews per status"""
    status = serializers.CharField()
    count = serializers.IntegerField()

class EngineerMetricsSerializer(serializers.Serializer):
    """Aggregated metrics for an engineer"""
    total_reviews = serializers.IntegerField()
    total_closed = serializers.IntegerField()
    total_pending = serializers.IntegerField()
    completion_rate = serializers.FloatField()
    pending_percentage = serializers.FloatField()
    max_time_hours = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    min_time_hours = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    avg_time_hours = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    total_time_hours = serializers.DecimalField(max_digits=10, decimal_places=2, allow_null=True)
    status_breakdown = StatusBreakdownSerializer(many=True, read_only=True)

class EngineerListSerializer(serializers.ModelSerializer):
    """Engineer info with metrics"""
    full_name = serializers.SerializerMethodField()
    team_name = serializers.CharField(source='profile.team.name', read_only=True, allow_null=True)
    metrics = EngineerMetricsSerializer(source='*', read_only=True)
    
    class Meta:
        model = User
        fields = ['id', 'username', 'full_name', 'email', 'team_name', 'metrics']
    
    def get_full_name(self, obj):
        return obj.get_full_name() or obj.username

class PendingReviewSerializer(serializers.ModelSerializer):
    """Pending review details"""
    engineer_name = serializers.SerializerMethodField()
    engineer_id = serializers.SerializerMethodField()
    feature_name = serializers.CharField(source='feature.name', read_only=True)
    feature_id = serializers.CharField(source='feature.id', read_only=True)
    team_name = serializers.CharField(source='team.name', read_only=True)
    team_id = serializers.CharField(source='team.id', read_only=True)
    phase_name = serializers.CharField(source='sdlc_phase.name', read_only=True)
    phase_id = serializers.CharField(source='sdlc_phase.id', read_only=True)
    days_pending = serializers.SerializerMethodField()
    status_color = serializers.SerializerMethodField()
    
    class Meta:
        model = Review
        fields = [
            'id', 'engineer_name', 'engineer_id', 'feature_name', 'feature_id',
            'team_name', 'team_id', 'phase_name', 'phase_id', 'status',
            'status_color', 'created_at', 'days_pending', 'ado_url', 
            'total_time_spent'
        ]
    
    def get_engineer_name(self, obj):
        if obj.assigned_to:
            return obj.assigned_to.get_full_name() or obj.assigned_to.username
        return "Unassigned"
    
    def get_engineer_id(self, obj):
        return obj.assigned_to.id if obj.assigned_to else None
    
    def get_days_pending(self, obj):
        from django.utils import timezone
        return (timezone.now() - obj.created_at).days
    
    def get_status_color(self, obj):
        status_colors = {
            'open': '#0D6EFD',
            'started': '#4711F6',
            'in_progress': '#FF9800',
            'approved': '#28A745',
            'declined': '#DC3545',
            'review': '#6F42C1',
            'closed': '#6C757D',
        }
        return status_colors.get(obj.status, '#6C757D')
```

**Action Items:**
- [ ] Add all serializers to `core/serializers.py`
- [ ] Import necessary models and fields
- [ ] Test serializer with sample data

#### Step 2.2: Create ViewSet & Views
```python
# File: core/views.py

from rest_framework import viewsets, status as http_status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.db.models import Count, Sum, Max, Min, Avg, Q, DecimalField, F, Value
from django.utils import timezone
from datetime import timedelta
from django.contrib.auth.models import User

class EngineersMetricsViewSet(viewsets.ViewSet):
    """
    API endpoints for engineers metrics dashboard
    
    Endpoints:
    - GET /api/engineers/              # List all engineers with metrics
    - GET /api/engineers/<id>/metrics/ # Get specific engineer metrics
    - GET /api/engineers/pending-reviews/ # Get all pending reviews
    """
    
    permission_classes = [IsAuthenticated]
    
    def _get_date_range(self, date_filter):
        """Helper: Convert date filter string to date range"""
        today = timezone.now()
        
        date_ranges = {
            '7days': today - timedelta(days=7),
            '30days': today - timedelta(days=30),
            '90days': today - timedelta(days=90),
            '1year': today - timedelta(days=365),
            'all': None,
        }
        
        return date_ranges.get(date_filter, today - timedelta(days=7))
    
    def _build_engineers_queryset(self, start_date, team_id=None, statuses=None):
        """Helper: Build queryset with annotations for engineer metrics"""
        
        # Base filters
        review_filters = Q(reviews_assigned__isnull=False)
        if start_date:
            review_filters &= Q(reviews_assigned__created_at__gte=start_date)
        if team_id:
            review_filters &= Q(reviews_assigned__team_id=team_id)
        
        # Closed reviews filter
        closed_filters = review_filters & Q(
            reviews_assigned__status__in=['approved', 'declined', 'closed']
        )
        
        # Pending reviews filter
        pending_filters = review_filters & Q(
            reviews_assigned__status__in=['open', 'started', 'in_progress', 'review']
        )
        
        # Build queryset with annotations
        engineers = User.objects.filter(
            is_active=True
        ).select_related('profile__team').annotate(
            total_reviews=Count('reviews_assigned', filter=review_filters, distinct=True),
            total_closed=Count('reviews_assigned', filter=closed_filters, distinct=True),
            total_pending=Count('reviews_assigned', filter=pending_filters, distinct=True),
            max_time_hours=Max(
                'reviews_assigned__total_time_spent',
                filter=review_filters & Q(reviews_assigned__total_time_spent__isnull=False)
            ),
            min_time_hours=Min(
                'reviews_assigned__total_time_spent',
                filter=review_filters & Q(reviews_assigned__total_time_spent__isnull=False, 
                                        reviews_assigned__total_time_spent__gt=0)
            ),
            avg_time_hours=Avg(
                'reviews_assigned__total_time_spent',
                filter=review_filters & Q(reviews_assigned__total_time_spent__isnull=False)
            ),
            total_time_hours=Sum(
                'reviews_assigned__total_time_spent',
                filter=closed_filters & Q(reviews_assigned__total_time_spent__isnull=False)
            ),
        ).filter(total_reviews__gt=0).order_by('-total_reviews')
        
        return engineers
    
    def _calculate_metrics(self, engineer, start_date=None):
        """Helper: Calculate detailed metrics for an engineer"""
        
        filters = Q(assigned_to=engineer)
        if start_date:
            filters &= Q(created_at__gte=start_date)
        
        closed_filters = filters & Q(status__in=['approved', 'declined', 'closed'])
        pending_filters = filters & Q(status__in=['open', 'started', 'in_progress', 'review'])
        
        # Get counts
        total_reviews = Review.objects.filter(filters).count()
        total_closed = Review.objects.filter(closed_filters).count()
        total_pending = Review.objects.filter(pending_filters).count()
        
        # Calculate rates
        completion_rate = (total_closed / total_reviews * 100) if total_reviews > 0 else 0
        pending_percentage = (total_pending / total_reviews * 100) if total_reviews > 0 else 0
        
        # Get time metrics
        time_data = Review.objects.filter(
            filters,
            total_time_spent__isnull=False
        ).aggregate(
            max_time=Max('total_time_spent'),
            min_time=Min('total_time_spent'),
            avg_time=Avg('total_time_spent'),
        )
        
        total_time_data = Review.objects.filter(
            closed_filters,
            total_time_spent__isnull=False
        ).aggregate(
            total_time=Sum('total_time_spent')
        )
        
        # Get status breakdown
        status_breakdown = Review.objects.filter(filters).values('status').annotate(
            count=Count('id')
        )
        
        return {
            'total_reviews': total_reviews,
            'total_closed': total_closed,
            'total_pending': total_pending,
            'completion_rate': completion_rate,
            'pending_percentage': pending_percentage,
            'max_time_hours': time_data['max_time'],
            'min_time_hours': time_data['min_time'],
            'avg_time_hours': time_data['avg_time'],
            'total_time_hours': total_time_data['total_time'],
            'status_breakdown': list(status_breakdown),
        }
    
    @action(detail=False, methods=['get'])
    def list_engineers(self, request):
        """
        GET /api/engineers/
        
        List all engineers with their metrics
        
        Query Parameters:
        - date_filter: 7days, 30days, 90days, 1year, all (default: 7days)
        - team_id: UUID (optional)
        - status: comma-separated (optional)
        - page: int (default: 1)
        - page_size: int (default: 10, max: 100)
        - search: str (search by username/first_name/last_name)
        """
        
        # Get filters from query params
        date_filter = request.query_params.get('date_filter', '7days')
        team_id = request.query_params.get('team_id')
        status_filter = request.query_params.get('status')
        search = request.query_params.get('search', '').strip()
        
        start_date = self._get_date_range(date_filter)
        
        # Build queryset
        engineers = self._build_engineers_queryset(start_date, team_id)
        
        # Apply search
        if search:
            engineers = engineers.filter(
                Q(username__icontains=search) |
                Q(first_name__icontains=search) |
                Q(last_name__icontains=search)
            )
        
        # Paginate
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 10))
        page_size = min(page_size, 100)  # Max 100 per page
        
        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size
        
        total_count = engineers.count()
        paginated_engineers = engineers[start_idx:end_idx]
        
        # Serialize
        serializer = EngineerListSerializer(paginated_engineers, many=True)
        
        return Response({
            'count': total_count,
            'page': page,
            'page_size': page_size,
            'total_pages': (total_count + page_size - 1) // page_size,
            'results': serializer.data,
        })
    
    @action(detail=True, methods=['get'])
    def engineer_metrics(self, request, pk=None):
        """
        GET /api/engineers/<user_id>/metrics/
        
        Get detailed metrics for a specific engineer
        """
        try:
            engineer = User.objects.get(id=pk, is_active=True)
        except User.DoesNotExist:
            return Response(
                {'error': 'Engineer not found'},
                status=http_status.HTTP_404_NOT_FOUND
            )
        
        date_filter = request.query_params.get('date_filter', 'all')
        start_date = self._get_date_range(date_filter)
        
        metrics = self._calculate_metrics(engineer, start_date)
        
        # Get recent reviews
        recent_reviews = Review.objects.filter(
            assigned_to=engineer
        ).select_related('feature', 'team', 'sdlc_phase').order_by('-created_at')[:20]
        
        return Response({
            'engineer': {
                'id': engineer.id,
                'username': engineer.username,
                'first_name': engineer.first_name,
                'last_name': engineer.last_name,
                'email': engineer.email,
                'team': engineer.profile.team.name if engineer.profile.team else None,
            },
            'metrics': metrics,
            'recent_reviews': PendingReviewSerializer(recent_reviews, many=True).data,
        })
    
    @action(detail=False, methods=['get'])
    def pending_reviews(self, request):
        """
        GET /api/engineers/pending-reviews/
        
        Get all pending reviews (not closed)
        
        Query Parameters:
        - date_filter: 7days, 30days, 90days, 1year, all (default: 7days)
        - engineer_id: UUID (optional)
        - team_id: UUID (optional)
        - phase_id: UUID (optional)
        - status: comma-separated (optional)
        - page: int (default: 1)
        - page_size: int (default: 25)
        """
        
        date_filter = request.query_params.get('date_filter', '7days')
        engineer_id = request.query_params.get('engineer_id')
        team_id = request.query_params.get('team_id')
        phase_id = request.query_params.get('phase_id')
        status_filter = request.query_params.get('status')
        
        start_date = self._get_date_range(date_filter)
        
        # Build filters
        filters = Q(status__in=['open', 'started', 'in_progress', 'review'])
        
        if start_date:
            filters &= Q(created_at__gte=start_date)
        if engineer_id:
            filters &= Q(assigned_to_id=engineer_id)
        if team_id:
            filters &= Q(team_id=team_id)
        if phase_id:
            filters &= Q(sdlc_phase_id=phase_id)
        if status_filter:
            statuses = status_filter.split(',')
            filters &= Q(status__in=statuses)
        
        # Query
        pending_reviews = Review.objects.filter(filters).select_related(
            'assigned_to', 'feature__project', 'team', 'sdlc_phase'
        ).order_by('-created_at')
        
        # Paginate
        page = int(request.query_params.get('page', 1))
        page_size = int(request.query_params.get('page_size', 25))
        page_size = min(page_size, 100)
        
        start_idx = (page - 1) * page_size
        end_idx = start_idx + page_size
        
        total_count = pending_reviews.count()
        paginated = pending_reviews[start_idx:end_idx]
        
        serializer = PendingReviewSerializer(paginated, many=True)
        
        return Response({
            'count': total_count,
            'page': page,
            'page_size': page_size,
            'total_pages': (total_count + page_size - 1) // page_size,
            'results': serializer.data,
        })
```

**Action Items:**
- [ ] Add all code to `core/views.py`
- [ ] Import all required modules
- [ ] Test each endpoint with various filters

#### Step 2.3: Register URLs
```python
# File: core/urls.py

from rest_framework.routers import DefaultRouter
from core import views

router = DefaultRouter()
# ... existing routes ...

# Add new viewset
router.register(r'engineers', views.EngineersMetricsViewSet, basename='engineers')

urlpatterns = router.urls
```

**Action Items:**
- [ ] Add router registration to `core/urls.py`
- [ ] Test endpoints with Postman or curl

---

### Phase 3: Web UI (Templates & Views)

#### Step 3.1: Create UI Views
```python
# File: core/views_ui.py

from django.shortcuts import render
from django.contrib.auth.models import User
from core.models import Review, Team, SDLCPhase
from django.db.models import Count, Sum, Max, Min, Avg, Q
from django.utils import timezone
from datetime import timedelta

def engineers_list(request):
    """
    Display engineers metrics dashboard
    """
    # Get filters
    date_filter = request.GET.get('date_filter', 'last_week')
    engineer_id = request.GET.get('engineer_id')
    team_id = request.GET.get('team_id')
    status_filter = request.GET.getlist('status', ['open', 'started', 'in_progress', 'review'])
    
    # Calculate date range
    date_ranges = {
        'last_week': timezone.now() - timedelta(days=7),
        'monthly': timezone.now() - timedelta(days=30),
        'quarterly': timezone.now() - timedelta(days=90),
        'yearly': timezone.now() - timedelta(days=365),
        'all': None,
    }
    start_date = date_ranges.get(date_filter, timezone.now() - timedelta(days=7))
    
    # Build base filters
    review_filters = Q(reviews_assigned__isnull=False)
    if start_date:
        review_filters &= Q(reviews_assigned__created_at__gte=start_date)
    if team_id:
        review_filters &= Q(reviews_assigned__team_id=team_id)
    
    # Get engineers with metrics
    engineers = User.objects.filter(
        is_active=True
    ).select_related('profile__team').distinct().annotate(
        total_reviews=Count('reviews_assigned', filter=review_filters, distinct=True),
        total_closed=Count(
            'reviews_assigned',
            filter=review_filters & Q(reviews_assigned__status__in=['approved', 'declined', 'closed']),
            distinct=True
        ),
        total_pending=Count(
            'reviews_assigned',
            filter=review_filters & Q(reviews_assigned__status__in=['open', 'started', 'in_progress', 'review']),
            distinct=True
        ),
        max_time=Max('reviews_assigned__total_time_spent', filter=review_filters),
        min_time=Min('reviews_assigned__total_time_spent', filter=review_filters),
        avg_time=Avg('reviews_assigned__total_time_spent', filter=review_filters),
        total_time=Sum('reviews_assigned__total_time_spent', filter=review_filters & Q(reviews_assigned__status__in=['approved', 'declined', 'closed'])),
    ).filter(total_reviews__gt=0).order_by('-total_reviews')
    
    # Apply engineer filter
    if engineer_id:
        engineers = engineers.filter(id=engineer_id)
    
    # Get overall metrics (summary)
    all_reviews = Review.objects.filter(review_filters) if start_date else Review.objects.all()
    if team_id:
        all_reviews = all_reviews.filter(team_id=team_id)
    
    overall_metrics = {
        'total_assigned': all_reviews.count(),
        'total_closed': all_reviews.filter(status__in=['approved', 'declined', 'closed']).count(),
        'total_pending': all_reviews.filter(status__in=['open', 'started', 'in_progress', 'review']).count(),
    }
    
    # Get status breakdown
    status_breakdown = all_reviews.values('status').annotate(count=Count('id'))
    
    # Get pending reviews
    pending_reviews = Review.objects.filter(
        status__in=['open', 'started', 'in_progress', 'review'],
        assigned_to__isnull=False
    ).select_related('assigned_to', 'feature__project', 'team', 'sdlc_phase')
    
    if start_date:
        pending_reviews = pending_reviews.filter(created_at__gte=start_date)
    if team_id:
        pending_reviews = pending_reviews.filter(team_id=team_id)
    if engineer_id:
        pending_reviews = pending_reviews.filter(assigned_to_id=engineer_id)
    
    pending_reviews = pending_reviews.order_by('-created_at')[:50]
    
    context = {
        'engineers': engineers[:100],  # Limit for performance
        'overall_metrics': overall_metrics,
        'status_breakdown': status_breakdown,
        'pending_reviews': pending_reviews,
        'date_filter': date_filter,
        'engineer_id': engineer_id,
        'team_id': team_id,
        'teams': Team.objects.filter(is_active=True),
        'statuses': Review._meta.get_field('status').choices,
    }
    
    return render(request, 'engineers/engineers_list.html', context)


def engineer_detail(request, user_id):
    """
    Display detailed view for a specific engineer
    """
    try:
        engineer = User.objects.get(id=user_id, is_active=True)
    except User.DoesNotExist:
        return render(request, '404.html', status=404)
    
    date_filter = request.GET.get('date_filter', 'all')
    
    # Calculate date range
    date_ranges = {
        'last_week': timezone.now() - timedelta(days=7),
        'monthly': timezone.now() - timedelta(days=30),
        'quarterly': timezone.now() - timedelta(days=90),
        'yearly': timezone.now() - timedelta(days=365),
        'all': None,
    }
    start_date = date_ranges.get(date_filter)
    
    # Build filters
    filters = Q(assigned_to=engineer)
    if start_date:
        filters &= Q(created_at__gte=start_date)
    
    # Get metrics
    total_reviews = Review.objects.filter(filters).count()
    total_closed = Review.objects.filter(filters, status__in=['approved', 'declined', 'closed']).count()
    total_pending = Review.objects.filter(filters, status__in=['open', 'started', 'in_progress', 'review']).count()
    
    completion_rate = (total_closed / total_reviews * 100) if total_reviews > 0 else 0
    pending_percentage = (total_pending / total_reviews * 100) if total_reviews > 0 else 0
    
    # Time metrics
    time_data = Review.objects.filter(filters, total_time_spent__isnull=False).aggregate(
        max_time=Max('total_time_spent'),
        min_time=Min('total_time_spent'),
        avg_time=Avg('total_time_spent'),
        total_time=Sum('total_time_spent'),
    )
    
    # Status breakdown
    status_breakdown = Review.objects.filter(filters).values('status').annotate(count=Count('id'))
    
    # Get reviews
    reviews = Review.objects.filter(filters).select_related(
        'feature__project', 'team', 'sdlc_phase'
    ).order_by('-created_at')
    
    context = {
        'engineer': engineer,
        'total_reviews': total_reviews,
        'total_closed': total_closed,
        'total_pending': total_pending,
        'completion_rate': round(completion_rate, 1),
        'pending_percentage': round(pending_percentage, 1),
        'time_data': time_data,
        'status_breakdown': status_breakdown,
        'reviews': reviews[:50],
        'date_filter': date_filter,
    }
    
    return render(request, 'engineers/engineer_detail.html', context)
```

**Action Items:**
- [ ] Add views to `core/views_ui.py`
- [ ] Import all required models

#### Step 3.2: Register URLs
```python
# File: core/urls_ui.py

from django.urls import path
from core import views_ui

urlpatterns = [
    # ... existing paths ...
    
    # Add new engineers pages
    path('engineers/', views_ui.engineers_list, name='web:engineers-list'),
    path('engineers/<str:user_id>/', views_ui.engineer_detail, name='web:engineer-detail'),
]
```

**Action Items:**
- [ ] Add URL patterns to `core/urls_ui.py`

---

### Phase 4: Frontend Templates

#### Step 4.1: Create Base Template
```html
<!-- File: templates/engineers/engineers_list.html -->
{% extends "base/base.html" %}
{% load custom_filters %}

{% block title %}Engineers Performance Dashboard - SSDLC Portal{% endblock %}

{% block content %}
<div class="container-fluid py-4">
    <!-- Breadcrumb -->
    <nav aria-label="breadcrumb">
        <ol class="breadcrumb">
            <li class="breadcrumb-item"><a href="{% url 'web:home' %}">Home</a></li>
            <li class="breadcrumb-item active">Engineers Performance Dashboard</li>
        </ol>
    </nav>

    <!-- Header -->
    <div class="mb-4">
        <h1>Engineers Performance Dashboard</h1>
        <p class="text-muted">View detailed metrics for individual security reviewers</p>
    </div>

    <!-- Filter Bar (Sticky) -->
    <div class="card mb-4 sticky-top" style="z-index: 100;">
        <div class="card-body">
            <div class="row g-3">
                <div class="col-md-3">
                    <label for="dateFilter" class="form-label">📅 Date Range</label>
                    <select class="form-select" id="dateFilter" name="date_filter">
                        <option value="last_week" {% if date_filter == 'last_week' %}selected{% endif %}>Last 7 Days</option>
                        <option value="monthly" {% if date_filter == 'monthly' %}selected{% endif %}>Last 30 Days</option>
                        <option value="quarterly" {% if date_filter == 'quarterly' %}selected{% endif %}>Last 3 Months</option>
                        <option value="yearly" {% if date_filter == 'yearly' %}selected{% endif %}>This Year</option>
                        <option value="all" {% if date_filter == 'all' %}selected{% endif %}>All Time</option>
                    </select>
                </div>

                <div class="col-md-3">
                    <label for="engineerFilter" class="form-label">👤 Engineer Name</label>
                    <select class="form-select" id="engineerFilter" name="engineer_id">
                        <option value="">All Engineers</option>
                        {% for eng in engineers %}
                            <option value="{{ eng.id }}" {% if engineer_id == eng.id|stringformat:'s' %}selected{% endif %}>
                                {{ eng.get_full_name|default:eng.username }}
                            </option>
                        {% endfor %}
                    </select>
                </div>

                <div class="col-md-3">
                    <label for="teamFilter" class="form-label">🏢 Team</label>
                    <select class="form-select" id="teamFilter" name="team_id">
                        <option value="">All Teams</option>
                        {% for team in teams %}
                            <option value="{{ team.id }}" {% if team_id == team.id|stringformat:'s' %}selected{% endif %}>
                                {{ team.name }}
                            </option>
                        {% endfor %}
                    </select>
                </div>

                <div class="col-md-3 d-flex align-items-end gap-2">
                    <button class="btn btn-primary flex-fill" id="applyFilters">
                        <i class="fas fa-filter"></i> Apply Filters
                    </button>
                    <a href="{% url 'web:engineers-list' %}" class="btn btn-secondary">
                        <i class="fas fa-times"></i>
                    </a>
                </div>
            </div>
        </div>
    </div>

    <!-- KPI Cards (Row 1) -->
    <div class="row mb-4">
        <div class="col-md-4">
            <div class="card">
                <div class="card-body">
                    <div class="d-flex justify-content-between align-items-center">
                        <div>
                            <h6 class="card-title text-muted">Total Assigned</h6>
                            <h3>{{ overall_metrics.total_assigned }}</h3>
                            <small class="text-muted">All reviews ever assigned</small>
                        </div>
                        <div><i class="fas fa-chart-bar fa-2x text-primary"></i></div>
                    </div>
                </div>
            </div>
        </div>

        <div class="col-md-4">
            <div class="card">
                <div class="card-body">
                    <div class="d-flex justify-content-between align-items-center">
                        <div>
                            <h6 class="card-title text-muted">Total Closed</h6>
                            <h3 class="text-success">{{ overall_metrics.total_closed }}</h3>
                            <small class="text-muted">Approved/Declined reviews</small>
                        </div>
                        <div><i class="fas fa-check-circle fa-2x text-success"></i></div>
                    </div>
                </div>
            </div>
        </div>

        <div class="col-md-4">
            <div class="card">
                <div class="card-body">
                    <div class="d-flex justify-content-between align-items-center">
                        <div>
                            <h6 class="card-title text-muted">Pending (Active)</h6>
                            <h3 class="text-warning">{{ overall_metrics.total_pending }}</h3>
                            <small class="text-muted">Open/In Progress reviews</small>
                        </div>
                        <div><i class="fas fa-hourglass-half fa-2x text-warning"></i></div>
                    </div>
                </div>
            </div>
        </div>
    </div>

    <!-- Status Breakdown Cards -->
    <div class="row mb-4">
        {% for status_item in status_breakdown %}
            {% if status_item.status == 'open' %}
                {% set color = '#0D6EFD' %}
                {% set badge = '🔵' %}
            {% elif status_item.status == 'started' %}
                {% set color = '#4711F6' %}
                {% set badge = '🟣' %}
            {% elif status_item.status == 'in_progress' %}
                {% set color = '#FF9800' %}
                {% set badge = '🟠' %}
            {% elif status_item.status == 'approved' %}
                {% set color = '#28A745' %}
                {% set badge = '🟢' %}
            {% else %}
                {% set color = '#DC3545' %}
                {% set badge = '🔴' %}
            {% endif %}

            <div class="col-md-2 col-sm-4">
                <div class="card" style="border-left: 4px solid {{ color }};">
                    <div class="card-body text-center">
                        <h6 class="text-capitalize">{{ status_item.status }}</h6>
                        <h4>{{ status_item.count }}</h4>
                        <small class="text-muted">
                            {{ status_item.count|calc_percentage:overall_metrics.total_assigned }}%
                        </small>
                    </div>
                </div>
            </div>
        {% endfor %}
    </div>

    <!-- Engineers Performance Table -->
    <div class="card mb-4">
        <div class="card-header">
            <h5 class="card-title mb-0">Engineers Performance Metrics</h5>
        </div>
        <div class="table-responsive">
            <table class="table table-hover mb-0">
                <thead class="table-light">
                    <tr>
                        <th>Engineer</th>
                        <th class="text-center">Open</th>
                        <th class="text-center">Started</th>
                        <th class="text-center">In Progress</th>
                        <th class="text-center">Total Assigned</th>
                        <th>Avg Time (hrs)</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
                    {% for engineer in engineers %}
                        <tr>
                            <td>
                                <strong>{{ engineer.get_full_name|default:engineer.username }}</strong><br>
                                <small class="text-muted">{{ engineer.email }}</small>
                            </td>
                            <td class="text-center">
                                <span class="badge bg-primary">
                                    {% with open_count=engineer.reviews_assigned.filter status='open'|length %}
                                        {{ open_count }}
                                    {% endwith %}
                                </span>
                            </td>
                            <td class="text-center">
                                <span class="badge bg-info">
                                    {% with started_count=engineer.reviews_assigned.filter status='started'|length %}
                                        {{ started_count }}
                                    {% endwith %}
                                </span>
                            </td>
                            <td class="text-center">
                                <span class="badge bg-warning">
                                    {% with inprog_count=engineer.reviews_assigned.filter status='in_progress'|length %}
                                        {{ inprog_count }}
                                    {% endwith %}
                                </span>
                            </td>
                            <td class="text-center">{{ engineer.total_reviews }}</td>
                            <td>
                                {% if engineer.avg_time %}
                                    {{ engineer.avg_time|floatformat:1 }} hrs
                                {% else %}
                                    N/A
                                {% endif %}
                            </td>
                            <td>
                                <a href="{% url 'web:engineer-detail' engineer.id %}" class="btn btn-sm btn-outline-primary">
                                    <i class="fas fa-eye"></i> View
                                </a>
                            </td>
                        </tr>
                    {% empty %}
                        <tr>
                            <td colspan="7" class="text-center py-4 text-muted">
                                <i class="fas fa-inbox fa-2x mb-2 d-block"></i>
                                No engineers found matching your criteria
                            </td>
                        </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    </div>

    <!-- Pending Reviews Table -->
    <div class="card mb-4">
        <div class="card-header">
            <h5 class="card-title mb-0">Pending Reviews (Not Closed)</h5>
        </div>
        <div class="table-responsive">
            <table class="table table-hover mb-0">
                <thead class="table-light">
                    <tr>
                        <th>Engineer</th>
                        <th>Feature</th>
                        <th>Team</th>
                        <th>Phase</th>
                        <th>Status</th>
                        <th>Days Pending</th>
                        <th>Actions</th>
                    </tr>
                </thead>
                <tbody>
                    {% for review in pending_reviews %}
                        <tr>
                            <td>{{ review.assigned_to.get_full_name|default:"Unassigned" }}</td>
                            <td>{{ review.feature.name }}</td>
                            <td>{{ review.team.name }}</td>
                            <td>{{ review.sdlc_phase.name }}</td>
                            <td>
                                <span class="badge" style="background-color: {{ review|get_status_color }};">
                                    {{ review.get_status_display }}
                                </span>
                            </td>
                            <td>
                                {% with days=review|days_pending %}
                                    <span class="badge {% if days < 3 %}bg-success{% elif days < 7 %}bg-warning{% else %}bg-danger{% endif %}">
                                        {{ days }} days
                                    </span>
                                {% endwith %}
                            </td>
                            <td>
                                <a href="{% url 'web:review-detail' review.id %}" class="btn btn-sm btn-outline-primary">
                                    <i class="fas fa-eye"></i>
                                </a>
                            </td>
                        </tr>
                    {% empty %}
                        <tr>
                            <td colspan="7" class="text-center py-4 text-muted">
                                <i class="fas fa-check-circle fa-2x mb-2 d-block"></i>
                                No pending reviews
                            </td>
                        </tr>
                    {% endfor %}
                </tbody>
            </table>
        </div>
    </div>
</div>

<script>
    document.getElementById('applyFilters').addEventListener('click', function() {
        const url = new URL(window.location);
        url.searchParams.set('date_filter', document.getElementById('dateFilter').value);
        url.searchParams.set('engineer_id', document.getElementById('engineerFilter').value);
        url.searchParams.set('team_id', document.getElementById('teamFilter').value);
        window.location = url.toString();
    });

    // Allow Enter key to apply filters
    document.querySelectorAll('.form-select').forEach(select => {
        select.addEventListener('keypress', function(e) {
            if (e.key === 'Enter') {
                document.getElementById('applyFilters').click();
            }
        });
    });
</script>
{% endblock %}
```

**Action Items:**
- [ ] Create directory: `templates/engineers/`
- [ ] Create file: `templates/engineers/engineers_list.html`
- [ ] Add custom template filter for status color
- [ ] Test template rendering

#### Step 4.2: Create Detail Template
```html
<!-- File: templates/engineers/engineer_detail.html -->
<!-- Similar structure to above but with more detailed metrics -->
<!-- See ENGINEERS_PAGE_DESIGN_MOCKUPS.md for reference -->
```

**Action Items:**
- [ ] Create `engineer_detail.html` template
- [ ] Add profile section, charts, and detailed tables

---

## 3. Testing Checklist

### 3.1 Backend Testing
```bash
# Run tests
python manage.py test core.tests.EngineersMetricsTests

# Test each API endpoint
curl -u username:password http://localhost:8000/api/engineers/
curl -u username:password http://localhost:8000/api/engineers/pending-reviews/
curl -u username:password http://localhost:8000/api/engineers/{user_id}/metrics/
```

**Action Items:**
- [ ] Write unit tests for serializers
- [ ] Write tests for ViewSet endpoints
- [ ] Test filter combinations
- [ ] Test pagination
- [ ] Test with empty/no data

### 3.2 Frontend Testing
- [ ] Test responsive design (mobile, tablet, desktop)
- [ ] Test filter interactions
- [ ] Test pagination
- [ ] Test table sorting
- [ ] Test export functionality
- [ ] Test accessibility (keyboard navigation, screen readers)

### 3.3 Performance Testing
- [ ] Load test with 100+ engineers
- [ ] Load test with 10,000+ reviews
- [ ] Check query performance (use Django Debug Toolbar)
- [ ] Check page load time (<2s target)

---

## 4. Deployment Checklist

### 4.1 Pre-Deployment
- [ ] Run full test suite: `python manage.py test core`
- [ ] Check code quality: `flake8 core/`
- [ ] Run migrations: `python manage.py migrate`
- [ ] Collect static files: `python manage.py collectstatic`
- [ ] Check security: `python manage.py check --deploy`

### 4.2 Deployment Steps
```bash
# 1. Backup database
pg_dump ssdlc_portal > backup_$(date +%Y%m%d_%H%M%S).sql

# 2. Pull latest code
git pull origin main

# 3. Create migration (if DB changes)
python manage.py makemigrations core

# 4. Apply migrations
python manage.py migrate

# 5. Collect static files
python manage.py collectstatic --noinput

# 6. Restart application
sudo systemctl restart gunicorn  # or your app server

# 7. Verify deployment
curl http://localhost:8000/engineers/
```

### 4.3 Post-Deployment
- [ ] Verify API endpoints respond correctly
- [ ] Test UI in production
- [ ] Monitor error logs
- [ ] Check performance metrics
- [ ] Notify users of new feature

---

## 5. Quick Reference

### Files to Create
```
New Files:
- templates/engineers/engineers_list.html
- templates/engineers/engineer_detail.html
- static/js/engineers_dashboard.js (optional)
- static/css/engineers_dashboard.css (optional)

Modified Files:
- core/models.py (verify fields exist)
- core/serializers.py (add new serializers)
- core/views.py (add new ViewSet)
- core/views_ui.py (add new views)
- core/urls.py (register routes)
- core/urls_ui.py (register URL patterns)
```

### Key Database Fields
```
Review Model:
- assigned_to (ForeignKey to User)
- status (CharField with choices)
- created_at (DateTimeField)
- total_time_spent (DecimalField from ADO)
- ado_url (URLField)
```

### Key Query Patterns
```python
# Get engineers with metrics
engineers.annotate(
    total_reviews=Count('reviews_assigned', distinct=True),
    completion_rate=...
)

# Get pending reviews
Review.objects.filter(status__in=['open', 'started', 'in_progress'])

# Get time metrics from ADO
reviews.aggregate(
    max_time=Max('total_time_spent'),
    avg_time=Avg('total_time_spent')
)
```

---

## 6. Known Limitations & Future Work

### Current Limitations
- Only pulls data from Reviews already in the portal
- Time tracking requires ADO task linked to review
- No real-time updates (requires page refresh)
- Limited to 100 engineers per page (for performance)

### Future Enhancements
- [ ] Real-time updates via WebSockets
- [ ] Trend analysis with historical charts
- [ ] Machine learning predictions
- [ ] Automated workload balancing
- [ ] Bulk actions (reassign multiple reviews)
- [ ] Email alerts for overdue reviews

---

**Implementation Guide End**
