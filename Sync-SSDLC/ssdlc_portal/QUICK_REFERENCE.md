# SSDLC Portal - Quick Reference Guide

## Project Location
```
d:\Source\Internal developement\Sync-SSDLC\ssdlc_portal\
```

## Quick Start (5 minutes)

```bash
cd d:\Source\Internal\ developement\Sync-SSDLC\ssdlc_portal

# 1. Virtual Environment
python -m venv venv
venv\Scripts\activate

# 2. Install
pip install -r requirements.txt

# 3. Configure
cp .env.example .env
# Edit .env - change DB_PASSWORD if needed

# 4. Database
createdb ssdlc_portal
python manage.py migrate
python manage.py createsuperuser

# 5. Initialize
python manage.py shell < scripts/init_phases.py

# 6. Run
python manage.py runserver
```

**Access**: http://localhost:8000/admin/

---

## File Structure

```
ssdlc_portal/
├── manage.py                    # Django CLI
├── requirements.txt             # Dependencies
├── .env.example                 # Env template
├── README.md                    # Main docs
├── LEVEL_1_SETUP.md            # Setup guide
├── IMPLEMENTATION_SUMMARY.md    # What's built
├── QUICK_REFERENCE.md          # This file
│
├── ssdlc_project/              # Django project config
│   ├── settings.py             # All configurations
│   ├── urls.py                 # URL routing
│   ├── wsgi.py
│   └── asgi.py
│
├── core/                       # Main application
│   ├── models.py              # 8 database models
│   ├── admin.py               # Admin interface
│   ├── views.py               # API ViewSets
│   ├── serializers.py         # DRF serializers
│   ├── urls.py                # API routes
│   ├── signals.py             # Audit logging
│   ├── apps.py
│   ├── migrations/
│   └── tests/                 # (placeholder)
│
└── scripts/
    ├── init_phases.py         # Initialize SDLC phases
    └── load_test_data.py      # Load sample data
```

---

## Database Models (8 Total)

| Model | Purpose | Key Fields |
|-------|---------|-----------|
| **User** | Django user | username, email, password |
| **UserProfile** | App role/team | role, team, is_active |
| **Team** | Security teams | name, description, strength |
| **SDLCPhase** | Lifecycle phases | name, order_index (1-6) |
| **Project** | Product/Project | name, product_type, owner |
| **Feature** | Feature to review | project, name, status |
| **Review** | Core entity | feature, team, phase, status |
| **Document** | Attachments | feature/review, file, type |

**Plus: AuditLog** - Immutable change tracking

---

## API Endpoints Quick Ref

### Base URL
`http://localhost:8000/api/`

### Teams
```
GET    /teams/              # List all
POST   /teams/              # Create
GET    /teams/{id}/         # Detail
PUT    /teams/{id}/         # Update
DELETE /teams/{id}/         # Delete
GET    /teams/{id}/members/ # Get members
```

### Projects
```
GET    /projects/                   # List
POST   /projects/                   # Create
GET    /projects/{id}/              # Detail
PUT    /projects/{id}/              # Update
GET    /projects/{id}/features/     # Features list
GET    /projects/{id}/ssdlc_status/ # Completion %
```

### Features
```
GET    /features/                   # List
POST   /features/                   # Create
GET    /features/{id}/              # Detail
GET    /features/{id}/reviews/      # Reviews
GET    /features/{id}/review_matrix/ # Team×Phase grid
GET    /features/{id}/documents/    # Docs
```

### Reviews (Core)
```
GET    /reviews/                    # List
POST   /reviews/                    # Create
GET    /reviews/{id}/               # Detail
PUT    /reviews/{id}/               # Update fields
PATCH  /reviews/{id}/change_status/ # Change status
GET    /reviews/{id}/documents/     # Attached docs
```

### Other
```
GET    /sdlc-phases/    # All SDLC phases
GET    /users/          # List users
GET    /users/profiles/ # All user profiles
GET    /auth/me/        # Current user info
```

---

## Review Status Lifecycle

```
┌─────┐      ┌─────────┐      ┌──────────────┐
│Open │─────>│ Started │─────>│ In Progress  │
└─────┘      └─────────┘      └──────────────┘
                                 ↓      ↑
                            ┌──────┐   │
                            │Apprv │   │
                            └──────┘   │
                                      │
                            ┌─────────┘
                            │
                         ┌──────┐
                         │Decl'd│
                         └──────┘
```

**Rules:**
- `open` → `started`
- `started` → `in_progress`
- `in_progress` → `approved` (needs result_summary)
- `in_progress` → `declined`
- `declined` → `in_progress` (rework)

---

## Admin Interface Quick Tips

### Login
1. Go to http://localhost:8000/admin/
2. Use superuser credentials you created

### Common Tasks

**Create a Team**
- Click "Teams" → "Add Team"
- Fill: name, description, strength, role_description
- Save

**Create a Project**
- Click "Projects" → "Add Project"
- Fill: name, product_type, description, urls
- Assign owner
- Save

**Create a Feature**
- Open Project detail
- Find "Features" in bottom section
- Add new feature
- Fill: name, description, status

**Create a Review**
- Edit Feature
- Find "Reviews" section
- For each (team, phase) pair
- Status starts as "open"

**Check Audit Log**
- Click "Audit Logs"
- Browse changes (read-only)
- Filter by entity type, action, user

---

## Environment Configuration

### .env File

```ini
# Django
DEBUG=True                              # Set to False in production
SECRET_KEY=your-secret-key-here        # Change before deploying
ALLOWED_HOSTS=localhost,127.0.0.1      # Add production domain

# Database
DB_NAME=ssdlc_portal
DB_USER=postgres
DB_PASSWORD=postgres                   # Change if different
DB_HOST=localhost
DB_PORT=5432

# CORS (for frontend)
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://localhost:8000

# Microsoft Auth (Level 3)
MICROSOFT_CLIENT_ID=your-client-id
MICROSOFT_CLIENT_SECRET=your-secret
MICROSOFT_AUTHORITY=https://login.microsoftonline.com/common
MICROSOFT_REDIRECT_URI=http://localhost:8000/auth/callback/
```

---

## Common Commands

```bash
# Create new migrations
python manage.py makemigrations

# Apply migrations
python manage.py migrate

# Create superuser
python manage.py createsuperuser

# Run tests
python manage.py test core

# Django shell (interactive)
python manage.py shell

# Collect static files
python manage.py collectstatic

# Change port
python manage.py runserver 8001

# Run with more detail
python manage.py runserver --verbosity=2
```

---

## Testing the API

### Using curl

```bash
# Get teams (needs auth)
curl -u username:password http://localhost:8000/api/teams/

# Create project
curl -X POST http://localhost:8000/api/projects/ \
  -u username:password \
  -H "Content-Type: application/json" \
  -d '{
    "name": "Test App",
    "product_type": "saas",
    "description": "Test project"
  }'

# Update review status
curl -X PATCH http://localhost:8000/api/reviews/{id}/change_status/ \
  -u username:password \
  -H "Content-Type: application/json" \
  -d '{"status": "approved"}'
```

### Using Python

```python
import requests
from requests.auth import HTTPBasicAuth

url = "http://localhost:8000/api/teams/"
auth = HTTPBasicAuth('username', 'password')
response = requests.get(url, auth=auth)
print(response.json())
```

---

## Troubleshooting

### Port 8000 In Use
```bash
python manage.py runserver 8001
```

### Database Connection Error
```bash
# Check if PostgreSQL running
psql -U postgres

# Check connection in .env
# Verify DB exists: \l (in psql)

# Recreate if needed:
dropdb ssdlc_portal
createdb ssdlc_portal
python manage.py migrate
```

### Permission Denied
```bash
# Try this first:
python manage.py migrate --no-input
```

### Can't Login to Admin
```bash
# Reset superuser password:
python manage.py changepassword your_username
```

### Migrations Not Applied
```bash
python manage.py migrate core
python manage.py migrate
```

---

## Key Features Status

✅ **Complete in Level 1:**
- Database models
- Admin interface
- REST API
- Audit logging
- Status transitions

⏳ **Coming in Level 2:**
- Web UI / Dashboard
- Form templates
- Search UI

⏳ **Coming in Level 3:**
- Microsoft login
- Role-based access
- Team-scoped permissions

⏳ **Coming in Level 4:**
- Advanced reporting
- Notifications
- CI/CD integration

---

## Important Notes

### Authentication
- **Level 1**: Uses Django session auth (username/password)
- **Level 3**: Will add Microsoft Entra ID

### Permissions
- **Level 1**: All authenticated users can view/edit
- **Level 3**: Will implement RBAC

### Security
- Don't commit `.env` file (use `.env.example`)
- Change SECRET_KEY before production
- Use HTTPS in production
- Set DEBUG=False in production

---

## Getting Help

**Documentation Files:**
- `README.md` - Overview
- `LEVEL_1_SETUP.md` - Setup guide
- `IMPLEMENTATION_SUMMARY.md` - Architecture details
- `QUICK_REFERENCE.md` - This file

**In Code:**
- Models: `core/models.py` - Docstrings explain each model
- Admin: `core/admin.py` - Rich interface with explanations
- API: `core/views.py` - ViewSet documentation
- Serializers: `core/serializers.py` - Field mappings

**External:**
- Django: https://docs.djangoproject.com/
- DRF: https://www.django-rest-framework.org/
- PostgreSQL: https://www.postgresql.org/docs/

---

## Next Steps

### To Continue to Level 2:
1. Review LEVEL_1_SETUP.md completely
2. Get Level 1 running locally ✅
3. Test all endpoints via admin and API
4. Then request Level 2 (Frontend UI)

### Current Status:
**✅ LEVEL 1 - COMPLETE**
- Django project: Ready
- Database: Ready
- Admin: Ready
- API: Ready
- Documentation: Complete

**Ready for**: Development, Testing, Staging, Production (with config)

---

*Last Updated: January 2026*
*Version: Level 1 (Foundation)*
