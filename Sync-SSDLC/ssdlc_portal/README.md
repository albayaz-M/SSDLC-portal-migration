# SSDLC Governance Portal

A centralized web application for security teams to complete Security Software Development Lifecycle (SSDLC) reviews and provide formal confirmation/approval for products and features.

## Project Overview

The SSDLC Portal is designed to:
- **Centralize** governance across multiple products and features
- **Standardize** SDLC phases (Requirement, Design, Development, Testing, Deployment, Maintenance)
- **Track** team reviews, decisions, and approvals
- **Audit** all changes for compliance

## Technology Stack

- **Backend**: Django 5.0 with Django REST Framework
- **Database**: PostgreSQL
- **Frontend**: Django Admin (with optional React for matrix UI in future)
- **Authentication**: Microsoft Entra ID / Azure AD (coming in Level 3)
- **Additional**: Django Guardian (permissions), Simple History (audit), Django Filters

## Current Implementation Status

### ✅ Level 1: Basic App Creation with Database Setup (COMPLETED)

The foundation is now complete with:

**8 Database Models**:
1. Team - Security/compliance teams
2. UserProfile - Extended user roles and team assignment
3. SDLCPhase - Lifecycle phases (6 standard phases)
4. Project - Products requiring SSDLC governance
5. Feature - Features within projects
6. Review - Core entity (Team × Feature × Phase)
7. Document - Document storage for reviews
8. AuditLog - Immutable audit trail

**Features Implemented**:
- ✅ Complete Django admin interface with rich filtering and search
- ✅ REST API endpoints for all entities
- ✅ Status lifecycle management (Open → Started → InProgress → Approved/Declined)
- ✅ Automatic audit logging via Django signals
- ✅ UUID primary keys for all entities
- ✅ Comprehensive timestamps and history tracking
- ✅ Document attachment system
- ✅ Review matrix support (Team vs Phase per Feature)

### 🔄 Level 2: Adding Requirement Features (Basic Level) - PENDING

Will include:
- Frontend templates for CRUD operations
- Feature listing and filtering dashboards
- User-friendly forms for creating/editing entities
- Basic reporting and status views

### 🔄 Level 3: Authentication & Authorization - PENDING

Will include:
- Microsoft credential login integration
- Role-based access control (RBAC)
- Team-based permission scoping
- Single Sign-On (SSO) support

### 🔄 Level 4: Complete Feature Implementation - PENDING

Will include:
- All planned architecture features
- Advanced reporting and analytics
- Notification engine
- CI/CD integration
- Custom workflow configuration

## Quick Start

### Prerequisites
- Python 3.10+
- PostgreSQL 12+
- Git

### Installation

```bash
cd ssdlc_portal

# Create and activate virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your database credentials

# Setup database
createdb ssdlc_portal
python manage.py migrate

# Create admin user
python manage.py createsuperuser

# Load initial SDLC phases
python manage.py shell < scripts/init_phases.py

# Run server
python manage.py runserver
```

**Access**:
- Admin: http://localhost:8000/admin/
- API: http://localhost:8000/api/

## Project Structure

```
ssdlc_portal/
├── manage.py
├── requirements.txt
├── .env.example
├── README.md
├── LEVEL_1_SETUP.md
├── ssdlc_project/          # Django project configuration
│   ├── settings.py         # Settings with PostgreSQL, DRF, CORS
│   ├── urls.py
│   ├── wsgi.py
│   └── asgi.py
└── core/                   # Main application
    ├── models.py           # 8 models with history & audit
    ├── admin.py            # Rich admin interface
    ├── serializers.py      # DRF serializers
    ├── views.py            # ViewSets with custom actions
    ├── urls.py             # API routing
    ├── signals.py          # Audit logging
    ├── migrations/         # Auto-generated migrations
    └── tests/              # Unit tests (coming)
```

## API Overview

### Base URL
`/api/` - All endpoints require authentication

### Main Endpoints
- `GET/POST /teams/` - Team management
- `GET/POST /projects/` - Project management
- `GET/POST /features/` - Feature management
- `GET/POST /sdlc-phases/` - SDLC phase management
- `GET/POST /reviews/` - Review management
- `GET /users/` - User listing
- `GET /auth/me/` - Current user info

### Custom Actions
- `GET /projects/{id}/ssdlc_status/` - Project completion status
- `GET /features/{id}/review_matrix/` - Team × Phase matrix
- `PATCH /reviews/{id}/change_status/` - Status transition with validation

## Core Concepts

### Review Lifecycle
```
Open → Started → InProgress → Approved
                           ↓
                        Declined → InProgress (rework)
```

### Review Entity
A Review represents a specific team's review of a feature at a particular SDLC phase:
- Captures input details, findings, and decisions
- Tracks status and timeline
- Supports document attachments
- Includes audit trail

### Database Relationships
```
Project (1) ──┬─→ (Many) Features
              │
              └─→ (Many) Reviews ←─┬─── Team
                                   ├─── SDLCPhase
                                   └─→ Documents
                                   
User ──→ UserProfile ──→ Team
     ──→ Assigned Reviews
```

## Features by Level

### Level 1 (✅ Complete)
- Database schema with 8 models
- Django admin interface
- REST API framework
- Audit logging
- Status transitions

### Level 2 (Coming)
- Web UI for CRUD operations
- Dashboards and listing views
- Feature status overview
- Document uploads

### Level 3 (Coming)
- Microsoft Entra ID authentication
- Role-based access control (RBAC)
- Team-scoped permissions
- OAuth2/OIDC integration

### Level 4 (Coming)
- Advanced reporting
- Notification system
- Custom workflows
- CI/CD integration
- Analytics and insights

## Admin Interface Features

The Django admin provides:

**Team Management**
- CRUD operations with status badges
- Member view per team
- History tracking

**SDLC Phase Management**
- Phase ordering by sequence
- Activate/deactivate phases
- Description and ordering

**Project Management**
- Product type classification
- Owner assignment
- URL management
- Feature count metrics

**Feature Management**
- Status tracking (Draft → Released)
- Timeline management
- Review count metrics
- Document association

**Review Management**
- Status color-coded display
- Status transition tracking
- Comment management
- Document attachment
- Timeline capture

**Audit Logs**
- Read-only access
- Entity type filtering
- Change history with before/after values
- User and timestamp tracking

## Database Schema Highlights

### Unique Constraints
- One review per (Feature, Team, SDLCPhase) combination
- Unique team names
- Unique project names per product type

### Indexes
- Entity type + ID (for audit logs)
- Performed by + timestamp (for audit logs)

### Foreign Keys
- Cascading deletes for project → features
- Soft deletes (is_active flag) for team changes
- NULL handling for user references

## Configuration

### Environment Variables (.env)
```
DEBUG=True
SECRET_KEY=your-secret
ALLOWED_HOSTS=localhost,127.0.0.1
DB_NAME=ssdlc_portal
DB_USER=postgres
DB_PASSWORD=postgres
DB_HOST=localhost
DB_PORT=5432
```

### Django Settings Highlights
- PostgreSQL as primary database
- Django REST Framework with pagination
- CORS enabled for frontend development
- Simple History for model audit
- Guardian for object-level permissions
- Logging to console and file

## Development Workflow

### Making Model Changes
```bash
python manage.py makemigrations
python manage.py migrate
```

### Testing API
```bash
# Create test data via admin
# Then test endpoints:
curl http://localhost:8000/api/teams/ \
  -H "Authorization: Token YOUR_TOKEN"
```

### Running Tests
```bash
python manage.py test core
```

## Security Considerations

Current Level 1 setup:
- Uses Django's default authentication (Session-based)
- All endpoints require authentication
- Guardian integration ready for object permissions

Future (Level 3):
- Microsoft Entra ID OAuth2
- RBAC with role-based permissions
- Team-scoped data access
- Audit trail for compliance

## Troubleshooting

**Database Connection Issues**
- Verify PostgreSQL is running: `psql -U postgres`
- Check credentials in .env
- Ensure database exists: `createdb ssdlc_portal`

**Port Already in Use**
```bash
python manage.py runserver 8001
```

**Migration Errors**
```bash
python manage.py migrate --fake-initial
```

## Documentation Files

- **LEVEL_1_SETUP.md** - Detailed setup and installation guide
- **architectureplan.md** - Initial architecture and flow diagrams
- **Detailed plan.md** - Complete requirements and specifications
- **Tech_stack.md** - Technology choices and rationale

## Next Steps

1. **Level 2**: Build web UI with templates
   - Create feature listing page
   - Build CRUD forms for all entities
   - Create status dashboards

2. **Level 3**: Add authentication
   - Integrate Microsoft login
   - Implement RBAC
   - Add permission checks

3. **Level 4**: Complete features
   - Add advanced reporting
   - Build notifications
   - Implement CI/CD hooks

## Contributing

For development:
1. Create virtual environment
2. Install dependencies: `pip install -r requirements.txt`
3. Create feature branch
4. Make changes and test locally
5. Submit PR with documentation

## License

Internal Development - Organization Use Only

## Support

For questions about:
- Requirements: See Detailed plan.md
- Architecture: See architectureplan.md
- Setup: See LEVEL_1_SETUP.md
- Tech choices: See Tech_stack.md

---

**Current Version**: Level 1 (Database & API Foundation)
**Last Updated**: January 2026
