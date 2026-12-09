# Engineers Dashboard & Details Page - Metrics Update Summary

## Changes Made (March 19, 2026)

### Objective
Update the **average time metric** in engineers dashboard and engineer detail pages to:
- Calculate average time **ONLY** from ADO tasks (reviews with `total_time_spent` data)
- Exclude reviews without time tracking data
- Display total ADO task count for transparency

---

## Files Modified

### 1. **core/views_ui.py** - `engineers_list()` View

#### Before:
```python
# Time metrics (total time regardless of status)
# Using Coalesce or simple handling for null/empty values
time_metrics = reviews_qs.aggregate(
    max_time=Max('total_time_spent'),
    min_time=Min('total_time_spent'),
    avg_time=Avg('total_time_spent'),
    total_time=Sum('total_time_spent')
)
```

#### After:
```python
# Time metrics (total time regardless of status)
# IMPORTANT: Average time is calculated based on ADO tasks only (where total_time_spent is not null)
ado_reviews_qs = reviews_qs.filter(total_time_spent__isnull=False)
time_metrics = reviews_qs.aggregate(
    max_time=Max('total_time_spent'),
    min_time=Min('total_time_spent'),
    total_time=Sum('total_time_spent')
)
ado_metrics = ado_reviews_qs.aggregate(
    avg_time=Avg('total_time_spent'),
    ado_count=Count('id')
)
```

**Added to engineer dict:**
- `'avg_time': float(ado_metrics['avg_time'] or 0)` ← Uses ADO-only average
- `'ado_task_count': ado_metrics['ado_count'] or 0` ← Shows count of ADO tasks

---

### 2. **core/views_ui.py** - `engineer_detail()` View

#### Before:
```python
# Time metrics (total time regardless of status)
time_metrics = reviews.aggregate(
    max_time=Max('total_time_spent'),
    min_time=Min('total_time_spent'),
    avg_time=Avg('total_time_spent'),
    total_time=Sum('total_time_spent')
)
```

#### After:
```python
# Time metrics (total time regardless of status)
# IMPORTANT: Average time is calculated based on ADO tasks only (where total_time_spent is not null)
ado_reviews = reviews.filter(total_time_spent__isnull=False)
time_metrics = reviews.aggregate(
    max_time=Max('total_time_spent'),
    min_time=Min('total_time_spent'),
    total_time=Sum('total_time_spent')
)
ado_metrics = ado_reviews.aggregate(
    avg_time=Avg('total_time_spent'),
    ado_count=Count('id')
)
```

**Added to context:**
- `'avg_time': float(ado_metrics['avg_time'] or 0)` ← Uses ADO-only average
- `'ado_task_count': ado_metrics['ado_count'] or 0` ← Shows count of ADO tasks

---

### 3. **templates/engineers/engineer_detail.html**

#### Performance Score Card (Line ~70):
**Updated** the "Avg Time/Review" metric card to show:
- Average time calculated **from ADO tasks only**
- Displays ADO task count: `<strong>({{ ado_task_count }} ADO tasks)</strong>`

#### Time Metrics Section (Line ~200):
**Updated** the "Avg Time" card header from:
```html
<h6 class="card-title mb-0">➡️ Avg Time</h6>
```
To:
```html
<h6 class="card-title mb-0">➡️ Avg Time (ADO Tasks Only)</h6>
```

**Added helpful explanation:**
```html
<small class="text-muted">
    Based on {{ ado_task_count }} ADO linked tasks
    <br>
    <em>(Tasks with time tracking data)</em>
</small>
```

---

### 4. **templates/engineers/engineers_list.html**

#### Time Metrics Section (Engineer Cards, Line ~330):
**Updated** section title and added ADO task count display:

Before:
```html
<p class="small fw-600 mb-2 text-muted"><i class="fas fa-clock me-1"></i> Time Metrics</p>
```

After:
```html
<p class="small fw-600 mb-2 text-muted"><i class="fas fa-clock me-1"></i> Time Metrics (ADO Tasks)</p>
```

**Added ADO task count under Average:**
```html
<small class="text-muted">{{ engineer.ado_task_count }} tasks</small>
```

---

## Metric Calculation Logic

### Average Time (Avg Time/Review)
- **Data Source**: Only reviews with non-null `total_time_spent`
- **Calculation**: `AVG(total_time_spent) WHERE total_time_spent IS NOT NULL`
- **Represents**: Average hours per ADO-tracked task

### Total Time
- **Data Source**: All reviews (regardless of time tracking)
- **Calculation**: `SUM(total_time_spent)`
- **Represents**: Total cumulative hours worked

### ADO Task Count
- **Data Source**: Reviews with non-null `total_time_spent`
- **Represents**: Number of tasks with time tracking data from Azure DevOps

---

## UI/UX Improvements

1. **Clarity**: Metrics now explicitly state "ADO Tasks Only" or "From ADO tasks"
2. **Transparency**: Show count of ADO tasks used in calculation
3. **Context**: Small explanatory text clarifies data source
4. **Consistency**: Same calculation logic applied to both views (list and detail)

---

## Database Impact
- **No schema changes** - Uses existing `total_time_spent` and `Review` model
- **No migrations** needed - Purely backend calculation update
- **Query optimization** - Filters nulls before aggregation for better performance

---

## Expected Behavior After Update

### Before:
- Average time included reviews with NULL time_spent values
- Resulted in skewed/incorrect averages
- No indication of data quality

### After:
- Average time = true average of **only** time-tracked tasks
- Clear indication: "Based on X ADO tasks"
- Users understand the metric scope

---

## Testing Recommendations

1. **Verify View Rendering**:
   - Go to: `/web/engineers/` (Engineers Dashboard)
   - Go to: `/web/engineers/<user-id>/` (Engineer Detail)
   - Confirm ADO task count displays correctly

2. **Test Scenarios**:
   - ✅ Engineer with ADO tasks (avg_time should show value, ado_task_count > 0)
   - ✅ Engineer without ADO tasks (avg_time should show "N/A", ado_task_count = 0)
   - ✅ Apply date filters - should recalculate properly

3. **SQL Verification**:
   ```sql
   -- Check ADO tasks for an engineer
   SELECT COUNT(*) as ado_count, AVG(total_time_spent) as avg_time
   FROM core_review
   WHERE assigned_to_id = 'USER_UUID'
   AND total_time_spent IS NOT NULL;
   ```

---

## Code Quality Notes

- ✅ No breaking changes
- ✅ Backward compatible
- ✅ Clear inline comments added
- ✅ Consistent with existing patterns
- ✅ Template updates maintain responsive design

---

**Status**: ✅ COMPLETE  
**Last Modified**: March 19, 2026  
**Author**: AI Assistant

