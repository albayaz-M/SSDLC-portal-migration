# Release Planner - Feature Documentation

## Overview

The **Release Planner** is a new strategic dashboard designed to help leads and managers visualize upcoming releases, track feature completion, and optimize engineer allocation based on workload and availability.

### Purpose
- **Visualize Releases**: See all upcoming releases sorted by planned date
- **Track Progress**: Monitor how many features remain for each release
- **Manage Resources**: View engineer workload and identify available resources
- **Make Data-Driven Decisions**: Prioritize releases and allocate engineers based on capacity
- **Optimize Planning**: Get suggestions on which engineers should be assigned to reduce workload imbalance

---

## Features

### 1. **Release Overview**
- **Chronological Sorting**: Releases displayed in order of planned release date (next releases first)
- **Time Indicators**: 
  - Shows days until release
  - Color-coded status badges (danger = overdue, warning = within 7 days, info = future)
- **Quick Access**: Links to view full feature list and project details

### 2. **Feature Metrics Per Release**

For each release, the planner displays:

| Metric | Description |
|--------|-------------|
| **Total Features** | All features assigned to this release |
| **Completed Features** | Features with status "Approved" or "Released" |
| **Remaining Features** | Features not yet completed (requires assignment/review) |
| **Completion %** | Visual progress bar showing completion percentage |
| **Unassigned Features** | Yellow alert showing features with no assigned reviewers |

### 3. **Engineer Workload Analysis**

**Currently Assigned Engineers**
- Lists all engineers currently working on the release
- Shows number of reviews/tasks assigned to each engineer
- Helps identify who's busy on this release

**Suggested Assignments** (Yellow-highlighted)
- Engineers with the lowest current workload
- Ranked by number of current assignments
- Ideal candidates for additional work
- Criteria:
  - Engineers with ≤ 1 assignment shown as highest priority (strong suggestion)
  - Engineers with 2 assignments shown as secondary options

**Available Engineers Count**
- Total number of active reviewers/team leads available in the system

### 4. **Filtering & Search**

Users can filter the view by:
- **Product/Project**: Focus on specific products
- **Release Status**: 
  - Upcoming releases (default - next 30 days)
  - All releases (historical and future)
  - Overdue releases only
- **Team Specialization**: Filter by team (if selected)

### 5. **Interactive Elements**

- **View Features Button**: Drill down to feature list filtered by this release
- **Project Details Link**: Navigate to full project information
- **Engineer Badges**: Hover to see workload tooltips
- **Status Indicators**: Color-coded visual cues for quick scanning

---

## Data Flow & Logic

### Release Query Logic

1. **Fetch Releases**
   ```
   Releases that are:
   - Active (is_active = True)
   - Have planned dates (planned_release_date != NULL)
   - By default: planned_release_date >= NOW (upcoming)
   - Sorted by planned_release_date ASC (nearest first)
   - Limited to next 20 releases
   ```

2. **For Each Release, Calculate:**
   ```
   Features:
   - Total: All features where release = this_release
   - Completed: Features with status IN ['approved', 'released']
   - Remaining: Total - Completed
   - Completion %: (Completed / Total) * 100
   
   Engineers:
   - Current Workload: Count of Reviews assigned to this engineer for this release
   - Suggested: All engineers with < 3 total assignments (across all releases)
   - Sorted by current load (lowest first)
   ```

3. **Status Badge Logic**
   ```
   days_to_release = (release.planned_date - TODAY).days
   
   IF days_to_release < 0:
       Status = "OVERDUE" (red)
       Text = "Overdue by X days"
   ELSE IF days_to_release == 0:
       Status = "TODAY" (orange/warning)
       Text = "Today!"
   ELSE IF days_to_release <= 7:
       Status = "URGENT" (orange/warning)
       Text = "X days"
   ELSE:
       Status = "UPCOMING" (blue)
       Text = "X days"
   ```

---

## URL & Navigation

### Access Points

1. **Top Navigation Bar**
   - Location: Near Dashboard, after Dashboard link
   - Icon: Rocket icon 🚀
   - URL: `/release-planner/`

2. **URL Parameters**
   - Filter by Product: `?product=<project_uuid>`
   - Filter by Status: `?status=[upcoming|all|overdue]`
   - Filter by Team: `?team=<team_uuid>`
   - Combined: `/release-planner/?product=xxx&status=all&team=yyy`

---

## Technical Implementation

### Views (`core/views_ui.py`)

**Function**: `release_planner(request)`

**Location**: `core/views_ui.py` (lines ~2270+)

**Parameters:**
- `request.GET.product`: Project UUID for filtering
- `request.GET.status`: Release status filter (upcoming/all/overdue)
- `request.GET.team`: Team UUID for filtering (reserved for future use)

**Returns:**
- Template: `releases/release_planner.html`
- Context:
  ```python
  {
      'release_data': [
          {
              'release': Release object,
              'project': Project object,
              'total_features': int,
              'completed_features': int,
              'remaining_features': int,
              'completion_percent': int,
              'engineers_on_release': QuerySet,
              'suggested_engineers': list,
              'unassigned_features': list,
              'days_to_release': int,
              'status_badge': str,
              'status_text': str,
              'formatted_date': str,
          },
          ...
      ],
      'products': QuerySet,
      'teams': QuerySet,
      'filter_product': str,
      'filter_status': str,
      'filter_team': str,
      'total_releases': int,
      'total_remaining_features': int,
  }
  ```

### URL Routes (`core/urls_ui.py`)

**Added Route:**
```python
path('release-planner/', views_ui.release_planner, name='release-planner'),
```

### Template (`templates/releases/release_planner.html`)

**File**: `templates/releases/release_planner.html`

**Key Sections:**
1. **Page Header**: Title, overview stats
2. **Filter Section**: Product, Status, Team filters with submit button
3. **Info Alert**: Quick usage guide
4. **Release Cards**: Repeating card for each release showing:
   - Release metadata (project, version, date, status)
   - Feature metrics (completed, remaining, progress bar)
   - Unassigned features (if any)
   - Engineer workload (current and suggested)
   - Action buttons (view features, project details)
5. **Help Section**: Usage instructions

**Styling**:
- Bootstrap 5 for responsive grid layout
- Custom CSS for:
  - Release cards with left-border color coding
  - Engineer badges with hover effects
  - Suggested engineer highlighting (yellow)
  - Progress bar visualization
  - Responsive design for mobile/tablet

---

## Navigation Bar Update

### Changes to `templates/base/base.html`

**New Navigation Item** (inserted after Dashboard):
```html
<li class="nav-item">
    <a class="nav-link" href="{% url 'web:release-planner' %}">
        <i class="fas fa-rocket"></i> Release Planner
    </a>
</li>
```

**Position**: Between Dashboard and Projects links

---

## Current Limitations & Future Enhancements

### Current Implementation
✅ View-only interface - displays data clearly
✅ Filtering by product and release status
✅ Engineer workload visualization
✅ Suggested assignments (based on current load)
✅ Quick navigation to related pages
✅ Responsive design for all devices

### Future Enhancements (Not Implemented Yet)

1. **Drag-Drop Engineer Assignment**
   - Allow managers to drag engineers onto feature cards
   - Update assignments without leaving the page
   - Real-time validation of engineer availability

2. **Bulk Engineer Assignment**
   - Modal dialogs to assign multiple engineers at once
   - Template assignment suggestions
   - Batch update capabilities

3. **Historical Data & Trends**
   - Show previous release performance
   - Average time to completion metrics
   - Predictive completion dates based on velocity

4. **Custom Alerts & Notifications**
   - Email alerts for overdue releases
   - Slack integration for team updates
   - Risk indicators for releases with insufficient resources

5. **Export & Reporting**
   - Export to CSV/PDF
   - Generate release timeline reports
   - Create resource allocation summaries

6. **Advanced Filtering**
   - Filter by engineer specialty/team
   - Filter by feature complexity/severity
   - Date range selection
   - Multiple product selection

7. **Performance Metrics**
   - Estimated completion dates based on team velocity
   - Resource sufficiency indicators
   - Risk assessment dashboard

---

## Usage Scenarios

### Scenario 1: Release Manager Planning
**Task**: "I need to see which releases are coming up and if we have enough people assigned."

**Steps**:
1. Navigate to Release Planner from top nav
2. Default view shows upcoming releases sorted by date
3. Review "Remaining Features" and "Currently Assigned" columns
4. For releases with unassigned features, use "Suggested Assignments" to see who's available
5. Click "View Features" to see details and make assignments

### Scenario 2: Engineering Lead Resource Allocation
**Task**: "Which engineers have capacity to take on more work?"

**Steps**:
1. Go to Release Planner
2. Scan the "Suggested Assignments" section (yellow badges)
3. Engineers with "(0)" or "(1)" have the most available capacity
4. Click on their names to see full details
5. Use "View Features" to assign them to specific tasks

### Scenario 3: Executive Overview
**Task**: "Show me the overall health of our upcoming releases."

**Steps**:
1. Open Release Planner
2. Look at completion % bars and remaining features
3. Red overdue badges indicate problem releases
4. Summary stats at top show total remaining work
5. Use filters to focus on specific products/teams

---

## Data Model References

### Key Models Used

1. **Release Model**
   - `id`: UUID
   - `project`: ForeignKey to Project
   - `version`: CharField
   - `planned_release_date`: DateTimeField
   - `is_active`: BooleanField
   - `created_at`, `updated_at`: Timestamps

2. **Feature Model**
   - `id`: UUID
   - `project`: ForeignKey to Project
   - `release`: ForeignKey to Release (nullable)
   - `name`: CharField
   - `status`: CharField (choices: draft, in_progress, in_review, approved, released, on hold, backlog)
   - `is_released`: BooleanField
   - `is_active`: BooleanField

3. **Review Model**
   - `id`: UUID
   - `feature`: ForeignKey to Feature
   - `team`: ForeignKey to Team
   - `assigned_to`: ForeignKey to User (nullable)
   - `status`: CharField (choices: open, started, in_progress, approved, declined, review, closed)

4. **UserProfile Model**
   - `user`: OneToOne with User
   - `role`: CharField (choices: admin, project_owner, team_lead, reviewer, viewer)
   - `is_active`: BooleanField

---

## Testing Checklist

Before deployment, verify:

- [ ] Page loads without errors at `/release-planner/`
- [ ] Navigation link visible in header
- [ ] Displays upcoming releases sorted by date
- [ ] Feature counts are accurate (completed vs remaining)
- [ ] Engineer workload shows correct assignments
- [ ] Suggested engineers list appears (yellow highlighted)
- [ ] Product filter works correctly
- [ ] Status filter works (upcoming/all/overdue)
- [ ] View Features link navigates correctly
- [ ] Project Details link works
- [ ] Mobile responsive layout tested
- [ ] No 404 errors or missing data
- [ ] Pagination works for >20 releases
- [ ] Empty state shows proper message
- [ ] Tooltip text visible on hover

---

## File Locations Summary

| Component | File Path |
|-----------|-----------|
| View Function | `core/views_ui.py` (lines ~2270+) |
| URL Route | `core/urls_ui.py` (line ~61) |
| Template | `templates/releases/release_planner.html` |
| Navigation | `templates/base/base.html` (line ~27) |
| Documentation | `RELEASE_PLANNER_DOCUMENTATION.md` (this file) |

---

## Support & Questions

For questions or issues with the Release Planner:
1. Check the "How to Use" section on the page itself
2. Review this documentation
3. Contact the development team
4. Submit feature requests for enhancements

---

**Last Updated**: June 17, 2026
**Version**: 1.0 (Initial Release)
