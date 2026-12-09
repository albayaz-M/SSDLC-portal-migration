# Level 2 Web UI - Quick Start Guide

## Prerequisites

Ensure Level 1 is fully set up with:
- Django 5.0
- PostgreSQL database
- All dependencies from `requirements.txt`
- Django admin working with test data

## Quick Start (5 minutes)

### 1. Run Database Migrations
```bash
cd ssdlc_portal
python manage.py migrate
```

### 2. Load Sample Data (if not already loaded)
```bash
python manage.py runscript scripts.load_test_data
python manage.py runscript scripts.init_phases
```

### 3. Create Superuser (if needed)
```bash
python manage.py createsuperuser
```

### 4. Start Development Server
```bash
python manage.py runserver
```

### 5. Access the Portal
```
http://localhost:8000/
```

## URL Reference

### Home & Dashboard
- `http://localhost:8000/` - Home dashboard

### Projects
- `http://localhost:8000/projects/` - List all projects
- `http://localhost:8000/projects/<id>/` - View project
- `http://localhost:8000/projects/new/` - Create project
- `http://localhost:8000/projects/<id>/edit/` - Edit project
- `http://localhost:8000/projects/<id>/delete/` - Delete project

### Features
- `http://localhost:8000/features/` - List all features
- `http://localhost:8000/features/<id>/` - View feature
- `http://localhost:8000/features/new/` - Create feature
- `http://localhost:8000/features/<id>/edit/` - Edit feature
- `http://localhost:8000/features/<id>/delete/` - Delete feature

### Reviews
- `http://localhost:8000/reviews/` - List all reviews
- `http://localhost:8000/reviews/<id>/` - View review
- `http://localhost:8000/reviews/new/` - Create review
- `http://localhost:8000/reviews/<id>/edit/` - Edit review
- `http://localhost:8000/reviews/<id>/delete/` - Delete review

### Documents
- `http://localhost:8000/reviews/<review-id>/documents/upload/` - Upload document
- `http://localhost:8000/documents/<id>/delete/` - Delete document

### Reports
- `http://localhost:8000/matrix/project/<project-id>/` - Review matrix
- `http://localhost:8000/team/<team-id>/dashboard/` - Team dashboard

## Feature Walkthrough

### 1. Dashboard (Home Page)
**What to see:**
- 4 statistics cards: Projects, Features, Reviews, Teams count
- Recent projects list
- Recent reviews list
- SSDLC phases overview
- Quick action buttons

**Try this:**
- Click "New Project" button
- Click "New Feature" button
- Click "View Reviews" button
- Click on a project card

### 2. Projects Page
**What to see:**
- Table with all projects
- Search box for project names
- Filter by product type
- Filter by active/inactive status
- Pagination (20 per page)
- Action buttons (view, edit, delete)

**Try this:**
```
1. Search: Type "web" or "api" in search box
2. Filter: Select a product type from dropdown
3. Sort: Click column headers to sort
4. Create: Click "New Project" button
5. Edit: Click pencil icon on a project
6. Delete: Click trash icon (confirm deletion)
```

### 3. Project Detail
**What to see:**
- Project information (name, description, URLs)
- Owner and status
- Associated features table
- Overview statistics
- Quick action links

**Try this:**
```
1. Click on a project name to view details
2. Scroll down to see features
3. Click "New Feature" to add feature to this project
4. Click feature name to view feature details
5. Click "Review Matrix" to see features × phases grid
6. Click "Edit" to modify project
```

### 4. Features Page
**What to see:**
- Table with all features
- Search by feature name
- Filter by project
- Filter by status
- Features across all projects
- Review count per feature

**Try this:**
```
1. Search for a feature by name
2. Filter by specific project
3. Filter by status (planning, in_progress, etc.)
4. Create new feature
5. Click on feature to view details
```

### 5. Feature Detail
**What to see:**
- Feature name and project
- Description
- Status, dates (planned start/release)
- Active status indicator
- List of reviews for this feature
- Create new review option

**Try this:**
```
1. View feature information
2. Scroll to reviews section
3. Click "New Review" to start a review for this feature
4. Click "View" on a review to see review details
```

### 6. Reviews Page
**What to see:**
- Comprehensive review list
- Search by feature name or comments
- Filter by status (pending, in_review, approved, declined)
- Filter by team
- Filter by SDLC phase
- Filter by project
- Action buttons to view/edit/delete

**Try this:**
```
1. Use status filter to see pending reviews
2. Filter by specific team
3. Search for a feature name
4. Create new review
5. Click pencil to edit a review
6. Click trash to delete (with confirmation)
```

### 7. Review Detail
**What to see:**
- Review status with color badge
- Input details / checklist
- Result summary
- Comments
- Assigned team member
- Timeline (created, updated)
- Documents section with upload option

**Try this:**
```
1. Click on a review from the list
2. View all information about the review
3. Scroll down to documents section
4. Click upload button to add document
5. Click edit button to modify review
6. View linked feature and project
```

### 8. Review Matrix
**What to see:**
- Features listed vertically
- SSDLC phases listed horizontally
- Status badge at each intersection
- Team name for each review
- View/Create options for each cell
- Status legend

**Try this:**
```
1. Go to a project detail page
2. Click "Review Matrix" link
3. View the feature × phase grid
4. Click on a review link to see details
5. Click "+ Create" in empty cell to add review
6. See overall review coverage at a glance
```

### 9. Team Dashboard
**What to see:**
- Team name and overview
- 4 statistics: Total, Pending, Approved, Declined
- Performance progress bar
- Recent reviews table
- Team members (if available)

**Try this:**
```
1. Find a team and access its dashboard
2. View performance metrics
3. See recent reviews assigned to team
4. Check approval rate
```

## Form Examples

### Create a New Project
```
Name: Enterprise Web Portal
Product Type: Web App
Description: Main company portal for employee access
URLs: https://portal.company.com, https://dev-portal.company.com
Owner: [select from dropdown]
Active: [checked]
Click: Save Project
```

### Create a New Feature
```
Project: [select project]
Name: User Authentication Module
Description: OAuth2 integration for SSO
Status: in_progress
Planned Start: 2024-02-01
Planned Release: 2024-03-15
Active: [checked]
Click: Save Feature
```

### Create a New Review
```
Feature: [select feature]
Team: Security Team (or other team)
Phase: Design (or other phase)
Status: pending
Input Details:
  - Verify OAuth2 implementation follows best practices
  - Check token expiration policies
  - Review PKCE flow implementation
  
Result Summary:
  [After review is complete, summarize findings]
  
Comments: [Optional discussion notes]
Assigned To: [select reviewer]
Click: Save Review
```

### Upload Document
```
Document Type: evidence (or code, test_results, etc.)
File Name: oauth2-implementation-review.pdf
Upload File: [choose PDF file]
OR
File URL: https://example.com/documents/oauth2-review.pdf
Click: Upload Document
```

## Filtering Examples

### Show Pending Reviews Assigned to Team A
```
1. Go to Reviews page
2. Status filter: Select "Pending"
3. Team filter: Select "Team A"
4. Click Filter button
5. Result: Only pending Team A reviews
```

### Show All Features in Project X
```
1. Go to Features page
2. Project filter: Select "Project X"
3. Click Filter button
4. Result: All features from Project X
5. Create new one if needed
```

### Search for Specific Review
```
1. Go to Reviews page
2. Search box: Type feature name or comment text
3. Click Filter button (or auto-search)
4. Result: Matching reviews
```

## Common Tasks

### Add Review for Feature
```
1. Navigate to Features page
2. Find the feature → Click "View"
3. In reviews section, click "New Review"
4. Fill in form:
   - Team: Choose reviewing team
   - Phase: Choose SDLC phase
   - Status: Usually "pending"
   - Details: Add review checklist
5. Click "Save Review"
6. View saved review immediately
```

### Track Feature Through Review Process
```
1. Go to project detail page
2. Click "Review Matrix"
3. Find feature in left column
4. Follow across phases (left to right)
5. See review status at each phase
6. Click status badge to see full review
7. Update status as review completes
```

### Monitor Team Performance
```
1. Find team link or use team dropdown
2. Click "View Dashboard"
3. See metrics: Total, Pending, Approved, Declined
4. Review recent activity
5. Monitor approval rate
6. Filter by status in reviews page
```

## Data Entry Tips

### Best Practices
1. **Names**: Use clear, descriptive names (avoid abbreviations)
2. **Descriptions**: Provide context and purpose
3. **Dates**: Use consistent date format
4. **Status**: Keep reviews updated as they progress
5. **Teams**: Assign to appropriate review teams
6. **Documents**: Upload evidence and findings
7. **Comments**: Add notes for audit trail

### Validation Rules
- **Name**: Required for all entities
- **Project**: Required for features
- **Feature**: Required for reviews
- **Team**: Required for reviews
- **Phase**: Required for reviews
- **Dates**: End date should be after start date
- **URLs**: Should be valid URLs if provided
- **Files**: Supported formats only (PDF, DOC, etc.)

## Keyboard Navigation

### Tab Navigation
- Tab through form fields
- Shift+Tab to go back
- Enter to submit forms
- Escape to cancel dialogs

### Search & Filter
- Type in search box
- Use arrow keys to select filters
- Press Enter to apply filters
- Click "Filter" button to apply

## Troubleshooting

### Issue: Forms not submitting
**Solution:**
- Check for validation errors (red text)
- Ensure all required fields filled (marked with *)
- Check for JavaScript console errors (F12)

### Issue: Data not appearing
**Solution:**
- Refresh page (F5)
- Check filters are not hiding data
- Verify data was created (check list page)

### Issue: Slow loading
**Solution:**
- Check database connection
- Reduce date range filters
- Check internet speed
- Use pagination to limit data

### Issue: Delete operation not working
**Solution:**
- Confirm on delete confirmation page
- Check browser security settings
- Try different browser
- Check for permission issues

### Issue: Buttons not responding
**Solution:**
- Check JavaScript enabled
- Clear browser cache
- Check developer console for errors
- Reload page

## Performance Tips

### For Large Datasets
1. Use search/filter to narrow results
2. Pagination shows 20 items per page
3. Navigate using pagination links
4. Don't try to load 10,000 reviews on one page

### For Better Performance
1. Filter by status to see only relevant reviews
2. Filter by team to see team-specific work
3. Use date range filters
4. Archive old projects when complete

## Browser Recommendations

### Tested On
- Chrome 120+ (recommended)
- Firefox 121+
- Safari 17+
- Edge 120+

### Mobile
- iOS Safari
- Chrome Mobile
- Firefox Mobile

### Best Experience
- Desktop with 1920x1080+ resolution
- Chrome browser
- JavaScript enabled
- Cookies enabled

## Next Steps

### After Exploring Level 2
1. Review the REST API (Level 1) at `/api/`
2. Try API endpoints with Postman/curl
3. Test concurrent access (UI + API)
4. Plan data migration if using existing systems

### For Production Use
1. Set up HTTPS/SSL
2. Configure email for notifications
3. Set up database backups
4. Configure logging
5. Plan Level 3 authentication
6. Create user documentation
7. Plan data import

### For Development
1. Create custom report views
2. Add more filters as needed
3. Customize styling
4. Add API documentation
5. Set up CI/CD pipeline

## Support & Questions

### Resources
- Check LEVEL_2_COMPLETE.md for detailed documentation
- Review code comments in views and forms
- Check templates for HTML structure
- Review Django documentation

### Testing Recommendations
1. Create test data via admin
2. Test all CRUD operations
3. Test filtering on large datasets
4. Test on mobile device
5. Test form validation

