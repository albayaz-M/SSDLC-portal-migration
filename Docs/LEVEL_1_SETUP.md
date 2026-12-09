# SSDLC Portal - Level 1 Setup Guide

## Overview
This is Level 1 of the SSDLC Governance Portal project - **Basic App Creation with Database Setup**.

The foundational Django application has been created with complete database models, admin interface, and REST API structure.

## Project Structure

```
ssdlc_portal/
├── manage.py                          # Django management command
├── requirements.txt                   # Python dependencies
├── .env.example                       # Environment variables template
│
├── ssdlc_project/                     # Main Django project configuration
│   ├── __init__.py
│   ├── settings.py                    # Django settings and configuration
│   ├── urls.py                        # URL routing
│   ├── wsgi.py                        # WSGI application
│   └── asgi.py                        # ASGI application
│
└── core/                              # Main app - SSDLC Portal logic
    ├── __init__.py
    ├── apps.py                        # App configuration
    ├── models.py                      # Database models (8 entities)
    ├── admin.py                       # Django admin interface
    ├── serializers.py                 # DRF serializers for API
    ├── views.py                       # API viewsets
    ├── urls.py                        # App URL routing
    ├── signals.py                     # Django signals for audit logging
    └── migrations/
        └── __init__.py
```

## Database Models (Level 1 Complete)

### Core Entities Implemented:

1. **Team** - Security/Compliance teams (AppSec, Network, VAPT, etc.)
2. **UserProfile** - Extended user profile with role and team assignment
3. **SDLCPhase** - SDLC phases (Requirement, Design, Development, Testing, Deployment, Maintenance)
4. **Project** - Products/Projects needing SSDLC governance
5. **Feature** - Features within projects requiring review
6. **Review** - Core entity: Team × Feature × Phase SSDLC reviews
7. **Document** - Document storage for features and reviews
8. **AuditLog** - Immutable audit trail for compliance

### Key Features:
- ✅ UUID primary keys for all models
- ✅ Timestamps (created_at, updated_at) on all entities
- ✅ Simple History integration for audit trail
- ✅ Status tracking with valid transitions
- ✅ Support for multiple teams and features
- ✅ Document attachment capability

## Installation & Setup

### 1. Prerequisites
- Python 3.10+
- PostgreSQL 12+
- pip/virtualenv

### 2. Install Dependencies

```bash
# Navigate to project directory
cd ssdlc_portal

# Create virtual environment
python -m venv venv

# Activate virtual environment
# On Windows:
venv\Scripts\activate
# On Linux/Mac:
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Environment Configuration

```bash
# Copy example file
cp .env.example .env

# Edit .env with your settings (PostgreSQL connection, etc.)
# Key variables to set:
# - DB_HOST, DB_NAME, DB_USER, DB_PASSWORD
# - SECRET_KEY (generate a strong secret key)
```

### 4. Database Setup

```bash
# Create PostgreSQL database
createdb ssdlc_portal

# Apply migrations
python manage.py migrate

# Create superuser for admin access
python manage.py createsuperuser
# Follow the prompts to create an admin user
```

### 5. Load Initial Data (Optional)

Create initial SDLC phases:

```bash
python manage.py shell
```

Then run this Python code:

```python
from core.models import SDLCPhase

phases = [
    {'name': 'Requirement', 'order_index': 1},
    {'name': 'Design', 'order_index': 2},
    {'name': 'Development', 'order_index': 3},
    {'name': 'Testing', 'order_index': 4},
    {'name': 'Deployment', 'order_index': 5},
    {'name': 'Maintenance', 'order_index': 6},
]

for phase_data in phases:
    SDLCPhase.objects.create(**phase_data)

print("SDLC Phases created successfully!")
```

Exit shell:
```python
exit()
```

### 6. Run Development Server

```bash
python manage.py runserver

# Server will be available at http://localhost:8000
```

## Accessing the Application

### Admin Interface
- **URL**: http://localhost:8000/admin/
- **Login**: Use the superuser credentials you created

### API Endpoints (Base: `/api/`)
- `GET/POST /api/teams/` - Manage teams
- `GET/POST /api/projects/` - Manage projects
- `GET/POST /api/features/` - Manage features
- `GET/POST /api/sdlc-phases/` - Manage SDLC phases
- `GET/POST /api/reviews/` - Manage reviews
- `GET /api/users/` - View users
- `GET /api/auth/me/` - Get current user info

### Admin Interface Features (Implemented)

#### Team Management
- ✅ Create, read, update teams
- ✅ View team members
- ✅ Status indicators
- ✅ Full audit history

#### SDLC Phase Management
- ✅ Create and manage phases
- ✅ Set order/sequence
- ✅ Activate/deactivate phases

#### Project Management
- ✅ Create products with type and description
- ✅ Assign project owners
- ✅ View feature count per project
- ✅ Manage project URLs

#### Feature Management
- ✅ Create features under projects
- ✅ Track status and timeline
- ✅ View review count per feature
- ✅ Manage feature documents

#### Review Management
- ✅ View team × feature × phase reviews
- ✅ Input details and result summary
- ✅ Track status progression
- ✅ Assign reviewers
- ✅ Track timeline (created, started, completed, approved)
- ✅ Add comments
- ✅ Attach documents

#### User & Profile Management
- ✅ Manage user roles (Admin, ProjectOwner, TeamLead, Reviewer, Viewer)
- ✅ Assign users to teams
- ✅ View user profiles

#### Audit Logs (Read-only)
- ✅ View all system changes
- ✅ Track who made changes and when
- ✅ View previous and new values
- ✅ Filter by entity type and action

## API Usage Examples

### Get All Teams
```bash
curl -H "Authorization: Bearer YOUR_TOKEN" \
  http://localhost:8000/api/teams/
```

### Create a Project
```bash
curl -X POST http://localhost:8000/api/projects/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "name": "MyApp",
    "product_type": "saas",
    "description": "My SaaS application"
  }'
```

### Get SSDLC Status for a Project
```bash
curl http://localhost:8000/api/projects/{project_id}/ssdlc_status/ \
  -H "Authorization: Bearer YOUR_TOKEN"
```

### Create a Review
```bash
curl -X POST http://localhost:8000/api/reviews/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "feature": "feature-uuid",
    "team": "team-uuid",
    "sdlc_phase": "phase-uuid",
    "status": "open",
    "input_details": "Initial review details"
  }'
```

### Update Review Status
```bash
curl -X PATCH http://localhost:8000/api/reviews/{review_id}/change_status/ \
  -H "Authorization: Bearer YOUR_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"status": "approved"}'
```

## Key Validations & Business Logic

### Review Status Transitions
- `open` → `started`
- `started` → `in_progress`
- `in_progress` → `approved` (requires result_summary)
- `in_progress` → `declined`
- `declined` → `in_progress` (rework)

### Automatic Audit Logging
- User profile creation on new user
- Review status changes logged
- Timestamps tracked for review lifecycle

### Unique Constraints
- One review per (Feature, Team, SDLC Phase) combination
- Unique team names
- Unique phase names with order sequence

## Next Steps (Level 2, 3, 4)

**Level 2**: Add basic frontend features (CRUD forms, dashboards)
**Level 3**: Implement Microsoft authentication and authorization
**Level 4**: Add complete features from architecture plan (notifications, advanced reporting)

## Development Notes

### Adding New Migrations
After modifying models:
```bash
python manage.py makemigrations
python manage.py migrate
```

### Creating Test Data
```bash
python manage.py shell < scripts/load_test_data.py
```

### Running Tests
```bash
python manage.py test core
```

## Troubleshooting

### Database Connection Error
- Ensure PostgreSQL is running
- Verify DB credentials in .env
- Check firewall/network settings

### Port Already in Use
```bash
python manage.py runserver 0.0.0.0:8001
```

### Permission Denied on Migrations
```bash
python manage.py migrate --no-input
```

## Security Considerations (Pre-implementation)

For production deployment:
1. Set `DEBUG=False`
2. Use strong `SECRET_KEY`
3. Configure ALLOWED_HOSTS properly
4. Use environment variables for sensitive data
5. Enable HTTPS/TLS
6. Set up CORS correctly
7. Implement rate limiting
8. Use database user with limited permissions

## Support & Questions

Refer to the detailed architecture plan and tech stack documents for:
- Complete requirements specification
- API design details
- Security and compliance considerations
- Future enhancement roadmap
