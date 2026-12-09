# Engineers/Users Metrics Page - Specification Document

**Document Version:** 1.0  
**Date:** March 18, 2026  
**Status:** SPECIFICATION  
**Level:** SSDLC Portal Level 2 Enhancement  

---

## Executive Summary

This specification outlines the design and implementation of a **comprehensive Engineers/Users Metrics Dashboard** for the SSDLC Portal. This page will provide individual engineer performance insights with advanced filtering, detailed metrics, and professional UI/UX design. It extends the existing "Engineers Metrics" card in the Team Dashboard into a full-featured, dedicated page.

### Business Value
- **Individual Performance Tracking:** Monitor each engineer's workload and productivity
- **Data-Driven Decisions:** Analyze review times, completion rates, and quality metrics
- **Resource Management:** Identify bottlenecks and distribute workload effectively
- **Team Efficiency:** Benchmark performance against team averages
- **Compliance Visibility:** Track review compliance and approval patterns

---

## Table of Contents

1. [Page Overview](#page-overview)
2. [User Personas & Access](#user-personas--access)
3. [Dashboard Layout & Components](#dashboard-layout--components)
4. [Metrics Definitions](#metrics-definitions)
5. [Data Filters & Interactions](#data-filters--interactions)
6. [Data Sources & Database Queries](#data-sources--database-queries)
7. [API Requirements](#api-requirements)
8. [Frontend Implementation](#frontend-implementation)
9. [UI/UX Design Guidelines](#uiux-design-guidelines)
10. [Performance Considerations](#performance-considerations)
11. [Future Enhancements](#future-enhancements)
12. [Technical Stack](#technical-stack)

---

## 1. Page Overview

### 1.1 Purpose
Display detailed performance metrics for individual engineers/reviewers across the SSDLC Portal. The page aggregates review data, ADO task information, and timeline metrics into an interactive dashboard with real-time filters.

### 1.2 URL Structure
```
/engineers/                           # List all engineers with metrics
/engineers/<user_id>/                 # Individual engineer detailed view
/engineers/?team=<team_id>            # Engineers in specific team
/engineers/?filter=team&status=open   # Filtered view
```

### 1.3 Access Control (Role-Based)
| Role | Access | Permissions |
|------|--------|-------------|
| **Admin** | Full | View all engineers, export data, delete records |
| **Team Lead** | Team-scoped | View team members only, cannot edit |
| **Project Owner** | Project-scoped | View engineers assigned to their projects |
| **Reviewer** | Own metrics | View own data only |
| **Viewer** | Limited | View read-only dashboard |

---

## 2. User Personas & Access

### Persona 1: Team Lead (Primary User)
- **Need:** Monitor team capacity and individual workloads
- **Goals:** Track who is overloaded, see average completion times, identify blockers
- **Key Features Used:** Date filter, engineer dropdown, status metrics, pending reviews table

### Persona 2: Security Manager (Secondary User)
- **Need:** Strategic view of review capacity across all teams
- **Goals:** Benchmark performance, identify top performers, plan resource allocation
- **Key Features Used:** Team filter, custom date ranges, comparison metrics

### Persona 3: Individual Reviewer (Tertiary User)
- **Need:** Personal performance insights
- **Goals:** Track own metrics, see personal progress, understand workload
- **Key Features Used:** View own dashboard, compare to team average, see pending reviews

---

## 3. Dashboard Layout & Components

### 3.1 Page Structure (Responsive Grid Layout)

```
┌─────────────────────────────────────────────────────────────┐
│  HEADER: Engineers Performance Dashboard                    │
│  Breadcrumb: Home > Engineers                               │
└─────────────────────────────────────────────────────────────┘

┌─────────────────────────────────────────────────────────────┐
│  FILTER ROW (Sticky)                                        │
│  [Date Filter] [Engineer Filter] [Team Filter] [Status]    │
│  [Export] [Refresh]                                         │
└─────────────────────────────────────────────────────────────┘

┌──────────────────┬──────────────────┬──────────────────────┐
│ KEY METRICS (Row 1 - Responsive)                          │
├──────────────────┼──────────────────┼──────────────────────┤
│ Total Assigned   │ Total Closed     │ Pending/Not Closed  │
│ [Number] 24      │ [Number] 18      │ [Number] 6          │
│ With icon & %    │ With icon & %    │ With icon & %       │
└──────────────────┴──────────────────┴──────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│ TIME-BASED METRICS ROW (Row 2 - Responsive)                │
├──────────────┬──────────────┬──────────────┬────────────────┤
│ Max Time     │ Min Time     │ Avg Time     │ Total Time     │
│ 48.5 hrs     │ 2.5 hrs      │ 12.3 hrs     │ 221.4 hrs      │
│ With trend   │ With trend   │ With trend   │ With trend     │
└──────────────┴──────────────┴──────────────┴────────────────┘

┌──────────────────────────────────────────────────────────────┐
│ STATUS BREAKDOWN CARDS (Row 3 - 5 columns)                 │
├──────────┬──────────┬──────────┬──────────┬────────────────┤
│ Open     │ Started  │ In Prog  │ Approved │ Declined/Other │
│ [Count]  │ [Count]  │ [Count]  │ [Count]  │ [Count]        │
│ Color:   │ Color:   │ Color:   │ Color:   │ Color:         │
│ Blue     │ Indigo   │ Orange   │ Green    │ Red            │
└──────────┴──────────┴──────────┴──────────┴────────────────┘

┌──────────────────────────────────────────────────────────────┐
│ ENGINEERS TABLE: Currently Assigned Reviews (Not Closed)    │
│                                                              │
│ [Columns: Engineer | Open | Started | In Prog | Pending|All]│
│ [Row 1]: John Smith  | 2    | 1       | 3      | 6    | 18  │
│ [Row 2]: Jane Doe    | 1    | 2       | 0      | 3    | 12  │
│ [Row 3]: Bob Johnson | 0    | 0       | 0      | 0    | 5   │
│                                                              │
│ Pagination: [< 1 2 3 >] Showing 1-5 of 12 engineers        │
│ Actions: [View Details] [View Profile]                      │
└──────────────────────────────────────────────────────────────┘

┌──────────────────────────────────────────────────────────────┐
│ PENDING REVIEWS TABLE: Open & Not Approved                  │
│                                                              │
│ [Columns: Engineer | Feature | Team | Phase | Status | Days]│
│ [Row 1]: John Smith | Auth Module | AppSec | Design | Open | 5 │
│ [Row 2]: Jane Doe   | API v2      | Network | Dev   | Started | 2│
│                                                              │
│ Pagination & Sorting enabled                                │
│ Status badges with color coding                             │
└──────────────────────────────────────────────────────────────┘
```

### 3.2 Component Breakdown

#### **Component 1: Page Header**
```
- Page Title: "Engineers Performance Dashboard"
- Subtitle: "Detailed metrics for individual reviewers"
- Last Updated: Timestamp of data refresh
- Help Icon: Links to documentation
```

#### **Component 2: Filter Bar (Sticky/Fixed at Top)**
```
┌─────────────────────────────────────────────────┐
│ [📅 Date Range] [👤 Engineer Name] [Export] [🔄 Refresh] │
└─────────────────────────────────────────────────┘

- Date Filter: Dropdown with presets (Last Week, Monthly, etc.)
- Custom Date Range: Date picker for custom periods
- Engineer Filter: Multi-select dropdown (search enabled)
- Team Filter: Dropdown to show specific team only
- Status Filter: Multi-checkbox for review statuses
- Export Button: CSV/PDF export of visible data
- Refresh Button: Force data reload with spinner
```

#### **Component 3: Key Metrics Cards (KPIs)**
```
Each card contains:
- Icon (colored)
- Label (metric name)
- Large Number (metric value)
- Subtext (percentage change or comparison)
- Optional: Trend indicator (↑ ↓ →)
- Optional: Comparison to team average

Layout: Responsive grid
- Desktop (≥992px): 3 columns per row
- Tablet (768-992px): 2 columns per row
- Mobile (<768px): 1 column per row
```

#### **Component 4: Status Breakdown Cards (5 Cards)**
```
For each status (Open, Started, In Progress, Approved, Declined):
- Color-coded background (matches design system)
- Status name
- Total count
- Percentage of total
- Clickable: Filter table to show only this status
```

#### **Component 5: Engineers Performance Table**
```
Columns:
- Engineer Name (clickable → detail view)
- Open (count)
- Started (count)
- In Progress (count)
- Total Assigned (count)
- Avg Time per Review (hours)
- Actions (View Profile, View Details)

Features:
- Sortable by any column
- Paginated (10, 25, 50 per page)
- Row hover effects
- Status badges with colors
- Search by engineer name
```

#### **Component 6: Pending Reviews Table**
```
Columns:
- Engineer Name
- Feature Name
- Team Name
- SDLC Phase
- Review Status (badge)
- Days Assigned (with color gradient)
- ADO Link (if available)
- Actions (View, Edit)

Features:
- Sortable & searchable
- Color coding for days overdue (green <5, yellow 5-10, red >10)
- Paginated
- Export option
- Click row to view full review
```

---

## 4. Metrics Definitions

### 4.1 Key Performance Indicators (KPIs)

#### **Metric 1: Total Reviews Assigned**
- **Definition:** Count of all reviews ever assigned to the engineer (across all statuses)
- **Formula:** `COUNT(Reviews WHERE assigned_to = engineer)`
- **Unit:** Integer (count)
- **Filter Scope:** Applied date filter
- **ADO Link:** Not directly from ADO, calculated from portal data

#### **Metric 2: Total Reviews Closed**
- **Definition:** Count of reviews with status in ['approved', 'declined', 'closed']
- **Formula:** `COUNT(Reviews WHERE assigned_to = engineer AND status IN ['approved', 'declined', 'closed'])`
- **Unit:** Integer (count)
- **Percentage:** `(Closed / Total) * 100`

#### **Metric 3: Pending/Not Closed Reviews**
- **Definition:** Count of reviews NOT in closed state (open, started, in_progress, review)
- **Formula:** `COUNT(Reviews WHERE assigned_to = engineer AND status NOT IN ['approved', 'declined', 'closed'])`
- **Unit:** Integer (count)
- **Color Code:** Orange/Warning (indicates active work)

#### **Metric 4: Maximum Time Taken (from ADO)**
- **Definition:** Longest duration any single review took (from creation to completion)
- **Formula:** `MAX(Review.total_time_spent) WHERE assigned_to = engineer AND Review.ado_url IS NOT NULL AND Review.total_time_spent IS NOT NULL`
- **Unit:** Decimal hours (e.g., 48.5 hrs)
- **Fallback:** "N/A" if no ADO-linked reviews
- **Data Source:** `Review.total_time_spent` field (populated from ADO)

#### **Metric 5: Minimum Time Taken (from ADO)**
- **Definition:** Shortest duration any single review took
- **Formula:** `MIN(Review.total_time_spent) WHERE assigned_to = engineer AND Review.ado_url IS NOT NULL AND Review.total_time_spent IS NOT NULL AND total_time_spent > 0`
- **Unit:** Decimal hours
- **Fallback:** "N/A" if no ADO-linked reviews

#### **Metric 6: Average Time Taken (from ADO)**
- **Definition:** Mean duration across all reviews with ADO data
- **Formula:** `AVG(Review.total_time_spent) WHERE assigned_to = engineer AND Review.ado_url IS NOT NULL AND Review.total_time_spent IS NOT NULL`
- **Unit:** Decimal hours (with 1 decimal place)
- **Fallback:** "N/A" if no ADO-linked reviews

#### **Metric 7: Total Time Spent (from ADO)**
- **Definition:** Sum of all time spent across completed reviews
- **Formula:** `SUM(Review.total_time_spent) WHERE assigned_to = engineer AND Review.status IN ['approved', 'declined', 'closed']`
- **Unit:** Decimal hours
- **Note:** Only includes reviews with ADO task linked
- **Fallback:** "0 hrs" if no data

#### **Metric 8: Review Status Breakdown**
- **Definition:** Count grouped by status
- **Formula (per status):** `COUNT(Reviews WHERE assigned_to = engineer AND status = 'specific_status')`
- **Unit:** Integer (per status)
- **Statuses Tracked:**
  - `open`: Not yet started
  - `started`: Work has begun
  - `in_progress`: Active work
  - `approved`: Completed successfully
  - `declined`: Not approved, need rework
  - `review`: Under review
  - `closed`: Archive state

### 4.2 Derived Metrics (Calculated on Frontend/Backend)

#### **Metric: Completion Rate**
- **Formula:** `(Closed / Total Assigned) * 100`
- **Unit:** Percentage
- **Display:** With trend (↑ if improved, ↓ if declined)

#### **Metric: Pending Percentage**
- **Formula:** `(Pending / Total Assigned) * 100`
- **Unit:** Percentage
- **Warning:** Highlight if > 50%

#### **Metric: Days Since Assigned**
- **For each pending review:**
- **Formula:** `(Today - Review.assigned_at) in days`
- **Color Code:**
  - Green: < 3 days
  - Yellow: 3-7 days
  - Red: > 7 days (overdue)

---

## 5. Data Filters & Interactions

### 5.1 Filter Types

#### **Filter 1: Date Range**
- **Type:** Dropdown with presets + custom date picker
- **Options:**
  ```
  - Last 7 Days (default)
  - Last 30 Days (Monthly)
  - Last 3 Months (Quarterly)
  - This Year
  - All Time
  - Custom (date picker)
  ```
- **Applied To:** Review creation date and assigned date
- **Logic:** `WHERE review.created_at >= start_date AND review.created_at <= end_date`
- **Reset:** "Clear Filter" button to reset to default

#### **Filter 2: Engineer/User Name**
- **Type:** Multi-select dropdown with search
- **Data Source:** List of all active users in the system
- **Search:** Type to filter by first name, last name, username
- **Select All:** Checkbox to select all engineers
- **Default:** Show all engineers
- **Applied To:** `assigned_to` field

#### **Filter 3: Team**
- **Type:** Dropdown (single select)
- **Data Source:** List of all active teams
- **Logic:** Filter users by team membership, then show their reviews
- **Integration:** Can be combined with engineer filter

#### **Filter 4: Review Status**
- **Type:** Multi-checkbox filter
- **Options:** open, started, in_progress, approved, declined, review, closed
- **Logic:** OR operation (show reviews matching ANY selected status)
- **Default:** Exclude 'closed' status (focus on active reviews)

#### **Filter 5: SDLC Phase**
- **Type:** Multi-checkbox filter
- **Options:** Requirement, Design, Development, Testing, Deployment, Maintenance
- **Logic:** OR operation

### 5.2 Filter Interactions

#### **Interaction Logic:**
```
All filters work with AND logic:
- Filter A AND Filter B AND Filter C

Within multi-select filters:
- Status: (open OR started OR in_progress)
```

#### **Filter Persistence:**
- Save filter state in URL query parameters
- Example: `/engineers/?date=7days&engineer=john&status=open,started`
- Allow bookmark/share URL with filters
- Optional: Save to browser localStorage

#### **Clear Filters:**
```
[Clear All Filters] button
- Resets to default state
- Shows all engineers
- Default date = last 7 days
```

### 5.3 Interactions & Actions

#### **Action 1: View Engineer Details**
- Click engineer name in table → Navigate to `/engineers/<user_id>/`
- Shows full profile, historical metrics, trend analysis

#### **Action 2: View Review Details**
- Click review row in pending table → Navigate to review detail page
- Shows full review information, ADO link, timeline

#### **Action 3: Export Data**
- Button: "Export to CSV" or "Export to PDF"
- Exports visible data (respects current filters)
- Filename: `engineers_metrics_2026-03-18.csv`

#### **Action 4: Refresh Data**
- Button: "🔄 Refresh"
- Shows loading spinner
- Re-fetches data from backend (useful for real-time updates)

#### **Action 5: Sort Table Columns**
- Click column header to sort ascending/descending
- Visual indicator (↑ ↓) shows sort direction
- Sorting persists in session

---

## 6. Data Sources & Database Queries

### 6.1 Data Models Involved

```
Model Dependencies:
- Review (core model)
  - assigned_to → User (ForeignKey)
  - status → CharField (choices)
  - created_at → DateTimeField
  - assigned_at → DateTimeField (if exists, else created_at)
  - total_time_spent → DecimalField (from ADO)
  - ado_url → URLField
  - started_at → DateTimeField
  - completed_at → DateTimeField
  - approved_at → DateTimeField
  - feature → Feature (ForeignKey)
  - team → Team (ForeignKey)
  - sdlc_phase → SDLCPhase (ForeignKey)

- User (Django built-in)
  - username
  - first_name
  - last_name
  - is_active

- UserProfile (extension)
  - user → OneToOne(User)
  - team → ForeignKey(Team)
  - role → CharField

- Feature
  - name → CharField
  - project → ForeignKey(Project)

- Team
  - name → CharField

- SDLCPhase
  - name → CharField
```

### 6.2 Key Database Queries

#### **Query 1: Get All Active Engineers**
```python
from django.contrib.auth.models import User
from django.db.models import Count, Sum, Max, Min, Avg, Q
from django.utils import timezone
from datetime import timedelta

# Base query: All active users with at least one review
engineers = User.objects.filter(
    is_active=True,
    reviews_assigned__isnull=False
).distinct()

# Add annotations for metrics
engineers = engineers.annotate(
    total_reviews=Count('reviews_assigned', distinct=True),
    total_closed=Count(
        'reviews_assigned',
        filter=Q(reviews_assigned__status__in=['approved', 'declined', 'closed']),
        distinct=True
    ),
    total_pending=Count(
        'reviews_assigned',
        filter=Q(reviews_assigned__status__in=['open', 'started', 'in_progress', 'review']),
        distinct=True
    ),
    max_time=Max('reviews_assigned__total_time_spent'),
    min_time=Min('reviews_assigned__total_time_spent'),
    avg_time=Avg('reviews_assigned__total_time_spent'),
    total_time=Sum('reviews_assigned__total_time_spent')
).order_by('-total_reviews')
```

#### **Query 2: Get Reviews by Date Range**
```python
# Apply date filter
start_date = timezone.now() - timedelta(days=7)
reviews = Review.objects.filter(
    created_at__gte=start_date,
    assigned_to__isnull=False
)
```

#### **Query 3: Get Status Breakdown**
```python
from django.db.models import Count

status_breakdown = Review.objects.filter(
    assigned_to=engineer,
    created_at__gte=start_date
).values('status').annotate(
    count=Count('id')
).order_by('status')

# Result:
# [
#     {'status': 'open', 'count': 3},
#     {'status': 'started', 'count': 2},
#     ...
# ]
```

#### **Query 4: Get Pending Reviews (Not Closed)**
```python
pending_reviews = Review.objects.filter(
    status__in=['open', 'started', 'in_progress', 'review'],
    created_at__gte=start_date
).select_related(
    'assigned_to',
    'feature__project',
    'team',
    'sdlc_phase'
).order_by('created_at')
```

### 6.3 Performance Optimization

#### **Database Indexes Needed:**
```sql
-- Add to migrations if not present
CREATE INDEX idx_review_assigned_to ON core_review(assigned_to_id);
CREATE INDEX idx_review_status ON core_review(status);
CREATE INDEX idx_review_created_at ON core_review(created_at);
CREATE INDEX idx_review_assigned_to_status ON core_review(assigned_to_id, status);
```

#### **Query Optimization Strategies:**
- Use `select_related()` for ForeignKey joins
- Use `prefetch_related()` for reverse relationships
- Use `only()` and `defer()` to limit fields
- Cache complex aggregations with Redis (optional)
- Paginate large result sets

```python
# Optimized query example
engineers = User.objects.filter(
    is_active=True,
    reviews_assigned__isnull=False
).select_related(
    'profile__team'
).distinct().annotate(
    total_reviews=Count('reviews_assigned', distinct=True),
    # ... other annotations
)
```

---

## 7. API Requirements

### 7.1 New Endpoints to Create

#### **Endpoint 1: GET /api/engineers/**
```
Purpose: Get paginated list of all engineers with metrics
Method: GET
Auth Required: Yes (Team Lead or Admin)
Parameters:
  - page (int, default=1)
  - page_size (int, default=10, max=100)
  - date_filter (str, default='7days')
    Options: 7days, 30days, 90days, 1year, all
  - team_id (UUID, optional)
  - status (str, optional, comma-separated)
    e.g., 'open,started,in_progress'
  - search (str, optional) - search by engineer name

Response:
{
  "count": 25,
  "next": "http://api.example.com/engineers/?page=2",
  "previous": null,
  "results": [
    {
      "id": "user-uuid",
      "username": "john_smith",
      "first_name": "John",
      "last_name": "Smith",
      "team_name": "AppSec",
      "email": "john@example.com",
      "metrics": {
        "total_reviews": 24,
        "total_closed": 18,
        "total_pending": 6,
        "max_time_hours": 48.5,
        "min_time_hours": 2.5,
        "avg_time_hours": 12.3,
        "total_time_hours": 221.4,
        "status_breakdown": {
          "open": 2,
          "started": 1,
          "in_progress": 3,
          "approved": 10,
          "declined": 2,
          "review": 0,
          "closed": 4
        }
      }
    },
    ...
  ]
}
```

#### **Endpoint 2: GET /api/engineers/<user_id>/metrics/**
```
Purpose: Get detailed metrics for a specific engineer
Method: GET
Auth Required: Yes

Response:
{
  "engineer": {
    "id": "user-uuid",
    "username": "john_smith",
    "full_name": "John Smith"
  },
  "summary_metrics": {
    "total_reviews": 24,
    "total_closed": 18,
    "completion_rate": 75,
    "total_pending": 6,
    "pending_percentage": 25
  },
  "time_metrics": {
    "max_time_hours": 48.5,
    "min_time_hours": 2.5,
    "avg_time_hours": 12.3,
    "total_time_hours": 221.4
  },
  "status_breakdown": {
    "open": 2,
    "started": 1,
    "in_progress": 3,
    "approved": 10,
    "declined": 2,
    "review": 0,
    "closed": 4
  },
  "reviews": [
    {
      "id": "review-uuid",
      "feature_name": "Auth Module",
      "team_name": "AppSec",
      "phase_name": "Design",
      "status": "open",
      "created_at": "2026-03-10T10:30:00Z",
      "days_pending": 8,
      "ado_url": "https://dev.azure.com/...",
      "total_time_hours": 12.5
    }
  ]
}
```

#### **Endpoint 3: GET /api/engineers/pending-reviews/**
```
Purpose: Get all pending reviews across all engineers
Method: GET
Parameters:
  - date_filter
  - engineer_id (optional)
  - team_id (optional)
  - phase_id (optional)
  - status (optional)

Response:
{
  "count": 45,
  "results": [
    {
      "id": "review-uuid",
      "engineer": {
        "username": "john_smith",
        "full_name": "John Smith"
      },
      "feature": {
        "name": "Auth Module",
        "project_name": "Platform"
      },
      "team": "AppSec",
      "phase": "Design",
      "status": "open",
      "created_at": "2026-03-10T10:30:00Z",
      "days_pending": 8,
      "ado_url": "https://dev.azure.com/...",
      "priority": "high"
    }
  ]
}
```

### 7.2 Serializers Needed

```python
# In core/serializers.py

class EngineerMetricsSerializer(serializers.Serializer):
    total_reviews = serializers.IntegerField()
    total_closed = serializers.IntegerField()
    total_pending = serializers.IntegerField()
    max_time_hours = serializers.DecimalField(max_digits=10, decimal_places=2)
    min_time_hours = serializers.DecimalField(max_digits=10, decimal_places=2)
    avg_time_hours = serializers.DecimalField(max_digits=10, decimal_places=2)
    total_time_hours = serializers.DecimalField(max_digits=10, decimal_places=2)
    completion_rate = serializers.FloatField()
    pending_percentage = serializers.FloatField()
    status_breakdown = serializers.DictField()

class EngineerDetailSerializer(serializers.ModelSerializer):
    metrics = EngineerMetricsSerializer(source='*', read_only=True)
    team_name = serializers.CharField(source='profile.team.name', read_only=True)
    
    class Meta:
        model = User
        fields = ['id', 'username', 'first_name', 'last_name', 'email', 'team_name', 'metrics']

class PendingReviewSerializer(serializers.ModelSerializer):
    engineer_name = serializers.CharField(source='assigned_to.get_full_name', read_only=True)
    feature_name = serializers.CharField(source='feature.name', read_only=True)
    team_name = serializers.CharField(source='team.name', read_only=True)
    phase_name = serializers.CharField(source='sdlc_phase.name', read_only=True)
    days_pending = serializers.SerializerMethodField()
    
    class Meta:
        model = Review
        fields = ['id', 'engineer_name', 'feature_name', 'team_name', 'phase_name', 
                  'status', 'created_at', 'days_pending', 'ado_url', 'total_time_spent']
    
    def get_days_pending(self, obj):
        from django.utils import timezone
        return (timezone.now() - obj.created_at).days
```

### 7.3 ViewSets Needed

```python
# In core/views.py

from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response

class EngineersMetricsViewSet(viewsets.ViewSet):
    """
    API endpoints for engineers metrics dashboard
    """
    
    @action(detail=False, methods=['get'])
    def list_engineers(self, request):
        """GET /api/engineers/ - List all engineers with metrics"""
        # Implement filtering, pagination, aggregation
        pass
    
    @action(detail=True, methods=['get'])
    def engineer_metrics(self, request, pk=None):
        """GET /api/engineers/<id>/metrics/ - Get specific engineer metrics"""
        pass
    
    @action(detail=False, methods=['get'])
    def pending_reviews(self, request):
        """GET /api/engineers/pending-reviews/ - Get all pending reviews"""
        pass
    
    @action(detail=True, methods=['get'])
    def timeline(self, request, pk=None):
        """GET /api/engineers/<id>/timeline/ - Get review timeline for engineer"""
        pass
```

---

## 8. Frontend Implementation

### 8.1 Template Structure

#### **New Template: `templates/engineers/engineers_list.html`**
```
Extends: base/base.html

Sections:
1. Header with breadcrumb
2. Filter bar (sticky)
3. KPI cards (4 columns)
4. Status breakdown cards (5 columns)
5. Engineers performance table
6. Pending reviews table
7. Footer with pagination
```

#### **New Template: `templates/engineers/engineer_detail.html`**
```
Individual engineer view with:
1. Engineer info card
2. Historical charts (trend lines)
3. Detailed metrics
4. Review history table
5. Performance comparison to team average
```

### 8.2 JavaScript & Interactivity

#### **File: `static/js/engineers_dashboard.js`**

Key functions:
```javascript
// Load data based on filters
loadEngineerMetrics(filters)

// Update metrics display
updateMetricsCards(data)

// Update tables with new data
updateEngineersTable(engineers)

// Sort table columns
sortTable(columnName, direction)

// Export data
exportTableAsCSV()
exportTableAsPDF()

// Real-time search in table
filterEngineersTable(searchTerm)

// Handle filter changes
onFilterChange(filterType, value)

// Date range picker initialization
initializeDatePicker()
```

#### **File: `static/js/charts.js`** (Optional - for trend visualization)

Charts to include:
- Review status distribution (pie chart)
- Time trends (line chart)
- Engineer comparison (bar chart)
- Completion rate over time (area chart)

### 8.3 Django Views Implementation

#### **File: `core/views_ui.py`** - Add new views

```python
def engineers_list(request):
    """
    Display engineers metrics dashboard with filters
    """
    date_filter = request.GET.get('date_filter', 'last_week')
    engineer_id = request.GET.get('engineer_id')
    team_id = request.GET.get('team_id')
    status_filter = request.GET.get('status', 'open,started,in_progress')
    
    # Build date range
    start_date = calculate_date_range(date_filter)
    
    # Query engineers
    engineers = get_engineers_metrics(start_date, team_id, status_filter)
    
    # Query overall metrics
    overall_metrics = get_overall_metrics(engineers, start_date)
    
    # Query pending reviews
    pending_reviews = get_pending_reviews(start_date, engineer_id, team_id)
    
    context = {
        'engineers': engineers,
        'overall_metrics': overall_metrics,
        'pending_reviews': pending_reviews,
        'date_filter': date_filter,
        'teams': Team.objects.filter(is_active=True),
        'statuses': Review.REVIEW_STATUS_CHOICES,
    }
    
    return render(request, 'engineers/engineers_list.html', context)


def engineer_detail(request, user_id):
    """
    Display detailed view for single engineer
    """
    user = User.objects.get(id=user_id)
    date_filter = request.GET.get('date_filter', 'all')
    start_date = calculate_date_range(date_filter)
    
    metrics = get_engineer_metrics(user, start_date)
    reviews = get_engineer_reviews(user, start_date)
    historical_data = get_engineer_historical_data(user)
    
    context = {
        'engineer': user,
        'metrics': metrics,
        'reviews': reviews,
        'historical_data': historical_data,
    }
    
    return render(request, 'engineers/engineer_detail.html', context)
```

---

## 9. UI/UX Design Guidelines

### 9.1 Color Scheme & Badges

```
Status Colors (consistent with existing):
- Open:          #0D6EFD (Blue)
- Started:       #4711F6 (Indigo)
- In Progress:   #FF9800 (Orange)
- Approved:      #28A745 (Green)
- Declined:      #DC3545 (Red)
- Review:        #6F42C1 (Purple)
- Closed:        #6C757D (Gray)

Metric Icons:
- Total Reviews:    📊 (chart-bar)
- Closed Reviews:   ✅ (check-circle)
- Pending Reviews:  ⏳ (hourglass)
- Max Time:         ⬆️ (arrow-up)
- Min Time:         ⬇️ (arrow-down)
- Avg Time:         ➡️ (arrow-right)
- Total Time:       📈 (chart-line)
```

### 9.2 Responsive Breakpoints

```
Mobile First Approach:

Desktop (≥992px):
- 3-4 columns per row for KPI cards
- Full table width
- Side-by-side filter groups

Tablet (768-992px):
- 2 columns per row for KPI cards
- Responsive table with horizontal scroll
- Stacked filter groups

Mobile (<768px):
- 1 column per row
- Carousel-style metric cards
- Vertical scrolling table
- Collapsed/hamburger filters
```

### 9.3 Interactive Elements

#### **Hover Effects:**
- Metric cards: Subtle shadow lift + color transition
- Table rows: Light background color change
- Buttons: Slight scale and shadow change

#### **Loading States:**
- Show skeleton loaders while data fetches
- Spinner on filter changes
- Disabled buttons during refresh

#### **Error States:**
- Empty state message when no data
- Error alert if API fails
- Retry button

### 9.4 Accessibility (WCAG 2.1 AA)

- ARIA labels for all filter controls
- Color not sole indicator (use icons + text)
- Keyboard navigation for filters and tables
- Alt text for all icons
- High contrast ratios (≥4.5:1)

---

## 10. Performance Considerations

### 10.1 Backend Performance

- **Query Optimization:** Use select_related, prefetch_related, only()
- **Database Indexes:** Create indexes on commonly filtered fields
- **Pagination:** Default 10 per page, max 100
- **Caching:** Cache engineer list for 5 minutes (Redis recommended)

### 10.2 Frontend Performance

- **Code Splitting:** Lazy load chart libraries if needed
- **Asset Optimization:** Minimize CSS/JS, use CDN for libraries
- **Image Optimization:** Use WebP format for icons
- **Tree Shaking:** Remove unused dependencies

### 10.3 Expected Load Times

| Component | Target | Notes |
|-----------|--------|-------|
| Page Load | < 2s | Initial metrics load |
| Filter Apply | < 1s | AJAX data update |
| Table Sort | < 500ms | Client-side sorting |
| Export | < 3s | CSV generation |

---

## 11. Future Enhancements

### Phase 2 (Post-MVP)
- [ ] Trend analysis with historical charts
- [ ] Engineer comparison view
- [ ] Performance benchmarking against team average
- [ ] Prediction models (estimated completion time)
- [ ] Notifications for overdue reviews
- [ ] Bulk actions (reassign, status update)

### Phase 3
- [ ] Real-time updates via WebSockets
- [ ] Mobile app view
- [ ] Integration with calendar systems
- [ ] Automated workload balancing recommendations
- [ ] Machine learning insights (anomaly detection)

---

## 12. Technical Stack

### 12.1 Backend
- **Framework:** Django 5.0
- **ORM:** Django ORM
- **API:** Django REST Framework (DRF)
- **Database:** PostgreSQL
- **Caching:** Optional (Redis)

### 12.2 Frontend
- **Template Engine:** Django Templates
- **CSS Framework:** Bootstrap 5
- **Icons:** Font Awesome 5
- **Tables:** DataTables (optional)
- **Charts:** Chart.js (optional)
- **Utilities:** Moment.js for date handling

### 12.3 Third-party Integrations
- **Azure DevOps:** For time tracking data
- **Django Simple History:** For audit trails
- **Django Guardian:** For permissions (future)

---

## 13. Implementation Roadmap

### Sprint 1: Backend API
- [ ] Create API endpoints (Sections 7.1-7.3)
- [ ] Implement serializers
- [ ] Add database queries and optimization
- [ ] Write unit tests

### Sprint 2: Frontend (Web UI)
- [ ] Create templates (Section 8.1)
- [ ] Implement views_ui.py functions (Section 8.3)
- [ ] Add JavaScript functionality (Section 8.2)
- [ ] Add CSS styling

### Sprint 3: Polish & Testing
- [ ] Responsive design testing
- [ ] Performance optimization
- [ ] User acceptance testing
- [ ] Documentation & deployment

---

## 14. Appendix: Wireframe ASCII

### Home Page Dashboard Layout

```
┌────────────────────────────────────────────────────────────────┐
│  🏠 SSDLC Portal > Engineers Performance Dashboard             │
└────────────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────────────┐
│ Filters: [📅 Last 7 Days ▼] [👤 All Engineers ▼] [Refresh 🔄] │
└────────────────────────────────────────────────────────────────┘

┌────────┬────────┬────────┬────────────────────────────────────┐
│ 📊 24  │ ✅ 18  │ ⏳ 6   │ Additional metrics...              │
│ Assigned│Closed │ Pending│                                    │
└────────┴────────┴────────┴────────────────────────────────────┘

┌──────┬──────┬──────┬──────┬─────────────┐
│ 2    │ 1    │ 3    │ 10   │ 2           │
│ Open │Start │InProg│Appr  │ Declined    │
└──────┴──────┴──────┴──────┴─────────────┘

┌────────────────────────────────────────────────────────────────┐
│ Engineer Performance Table                  [Sort][Filter][Exp]│
├──────────────┬─────┬─────┬──────┬─────┬────────┬────────────────┤
│ Engineer     │Open │Start│InProg│ Avg │ Total  │ Actions        │
├──────────────┼─────┼─────┼──────┼─────┼────────┼────────────────┤
│ John Smith   │ 2   │ 1   │ 3    │12.3 │ 221.4  │ [View][Profile]│
│ Jane Doe     │ 1   │ 2   │ 0    │ 8.5 │ 145.2  │ [View][Profile]│
│ Bob Johnson  │ 0   │ 0   │ 0    │ 5.2 │ 32.0   │ [View][Profile]│
└──────────────┴─────┴─────┴──────┴─────┴────────┴────────────────┘

┌────────────────────────────────────────────────────────────────┐
│ Pending Reviews (Not Closed)              [Sort][Filter][Export]│
├──────────┬──────────┬─────┬─────────┬────────┬─────┐            │
│ Engineer │ Feature  │Team │ Phase   │ Status │ Days│            │
├──────────┼──────────┼─────┼─────────┼────────┼─────┤            │
│ J. Smith │ Auth Mod │AppS │ Design  │ Open   │ 5   │            │
│ J. Doe   │ API v2   │Net  │ Dev     │Started │ 2   │            │
└──────────┴──────────┴─────┴─────────┴────────┴─────┘            │
```

---

## Document Control

| Version | Date | Author | Status | Notes |
|---------|------|--------|--------|-------|
| 1.0 | 2026-03-18 | AI Assistant | DRAFT | Initial specification |

---

**Document End**
