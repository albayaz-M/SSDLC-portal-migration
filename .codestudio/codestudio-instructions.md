# SSDLC Portal Agent Harness

The canonical project instructions and verification contract live in `.agent/`.
Read `.agent/instructions.md`, then run the session-start commands documented there.
Legacy project context is preserved in `.agent/project-context.md`.

The harness requires evidence-backed gates before a task can be completed. Do not
weaken thresholds, copy credentials, or claim security properties without a gate
artifact.

<!-- Legacy project instructions retained below for reference during migration. -->

# SSDLC Portal - AI Agent Instructions

## Project Overview

**SSDLC Portal** is a Django-based governance platform for managing Security Software Development Lifecycle (SSDLC) reviews. It enables security/compliance teams (AppSec, Network, VAPT) to review features across 6 SDLC phases (Requirement, Design, Development, Testing, Deployment, Maintenance) and track approval status.

**Tech Stack**: Django 5.0 + PostgreSQL + Django REST Framework + Django Admin  
**Current Level**: Level 2 (Web UI) - COMPLETE  
**Status**: Production-ready foundation with 40+ API endpoints and web templates

---

## Critical Architecture Patterns

### 1. **Review Matrix Model** (Core Data Flow)
- **Key Insight**: Review is not a simple 1:1 model. It creates a **3D matrix**: Feature × Team × SDLCPhase
- **Implementation**: `Review` model with `(feature, team, sdlc_phase)` unique constraint prevents duplicate reviews
- **Why It Matters**: The same feature may be reviewed by multiple teams in multiple phases. Each combination is ONE Review record.
- **Status Lifecycle**: `open` → `started` → `in_progress` → (`approved` | `declined` → `in_progress`)

### 2. **Audit Logging via Django Signals** (Not Explicit)
- Historical data is tracked using `django-simple-history` library
- Every model has a `history = HistoricalRecords()` field
- Audit log is **automatically captured** via signals in `core/signals.py`
- Do NOT manually create AuditLog entries—they're created by signals on model save/delete
- All changes visible in Django admin "History" tab

### 3. **UUID Primary Keys**
- All models use `UUID` as primary key, not auto-incrementing integers
- Example: `models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)`
- Frontend/API uses UUIDs in URLs: `/features/{uuid}/`

### 4. **User → UserProfile → Team Association**
- Django's built-in `User` model is extended with `UserProfile`
- `UserProfile` holds application-specific role (admin, project_owner, team_lead, reviewer, viewer)
- Users are assigned to teams via `UserProfile.team` ForeignKey
- This separation allows Django auth + custom role logic

---

## Developer Workflows

### Setting Up Development Environment
```bash
# From: d:\Source\Internal developement\Sync_SSDLC\Sync-SSDLC\ssdlc_portal\

# 1. Virtual environment
# Use the existing project venv on Windows PowerShell
.\venv\Scripts\Activate.ps1

# 2. Dependencies
.\venv\Scripts\python.exe -m pip install -r requirements.txt

# 3. Environment config
# PowerShell
Copy-Item .env.example .env
# Edit .env: update DB_PASSWORD if PostgreSQL password differs

# 4. Database
createdb ssdlc_portal
.\venv\Scripts\python.exe manage.py migrate

# 5. Create admin user
.\venv\Scripts\python.exe manage.py createsuperuser

# 6. Initialize SDLC phases (required!)
Get-Content scripts\init_phases.py | .\venv\Scripts\python.exe manage.py shell

# 7. Run
.\venv\Scripts\python.exe manage.py runserver
# → Admin: http://localhost:8000/admin/
# → API: http://localhost:8000/api/
```

### Making Model Changes
```bash
# 1. Modify core/models.py
# 2. Create migration
.\venv\Scripts\python.exe manage.py makemigrations

# 3. Review migration (check auto-generated file in core/migrations/)
# 4. Apply migration
.\venv\Scripts\python.exe manage.py migrate

# 5. If you added a new model: update admin.py, serializers.py, views.py, urls.py
```

### Testing API Endpoints
- **GUI**: http://localhost:8000/admin/ (Django admin has browsable API)
- **Manual**: Use curl with basic auth: `curl -u username:password http://localhost:8000/api/teams/`
- **Postman**: Import API routes from `core/urls.py`
- **Tests**: Run `.\venv\Scripts\python.exe manage.py test core`

### Adding New Templates
- Place in `templates/` directory with Bootstrap 5 structure
- Register route in `core/urls_ui.py`
- Add corresponding view in `core/views_ui.py`
- Forms go in `core/forms.py`, inherit from `ModelForm`

---

## Project Structure (Key Files)

```
ssdlc_portal/
├── core/
│   ├── models.py          ← 8 models: Team, UserProfile, SDLCPhase, Project, Feature, Review, Document, AuditLog
│   ├── views.py           ← REST API ViewSets (40+ endpoints)
│   ├── views_ui.py        ← Web UI views (18 templates, CRUD operations)
│   ├── urls.py            ← API routing
│   ├── urls_ui.py         ← Web UI routing  
│   ├── forms.py           ← ModelForms for web UI (ProjectForm, FeatureForm, ReviewForm, etc.)
│   ├── admin.py           ← Rich Django admin interface with custom actions
│   ├── serializers.py     ← DRF serializers for JSON
│   ├── signals.py         ← Auto-audit logging via django-simple-history
│   └── migrations/        ← Auto-generated, don't edit manually
├── templates/             ← 18 Bootstrap templates (auth, projects, features, reviews, reports)
├── static/                ← CSS, JS, static assets
├── ssdlc_project/         ← Django project config (settings, urls, wsgi, asgi)
├── scripts/               ← Utilities: init_phases.py (populate 6 SDLC phases), load_test_data.py
├── requirements.txt       ← Dependencies (Django 5.0, DRF, PostgreSQL, guardian, simple-history)
└── .env.example           ← Template for database and auth config
```

---

## Common Patterns & Conventions

### Adding a New Endpoint
1. **Modify `models.py`**: Define or update model
2. **Create migration**: `.\venv\Scripts\python.exe manage.py makemigrations`
3. **Update `serializers.py`**: Add `YourSerializer(serializers.ModelSerializer)`
4. **Update `views.py`**: Add `YourViewSet(viewsets.ModelViewSet)` with custom `@action` decorators if needed
5. **Update `core/urls.py`**: Register router: `router.register(r'yourmodels', YourViewSet)`
6. **Migrate**: `.\venv\Scripts\python.exe manage.py migrate`

### Example: Custom Action in ViewSet
```python
@action(detail=True, methods=['get'])
def custom_endpoint(self, request, pk=None):
    obj = self.get_object()
    # logic here
    return Response({'result': 'value'})
# Creates: GET /api/yourmodel/{id}/custom_endpoint/
```

### Adding a Web Form/Template
1. **Create form in `forms.py`**: `class YourForm(forms.ModelForm)` with `class Meta`
2. **Create view in `views_ui.py`**: Inherit from `CreateView`, `UpdateView`, or `DeleteView`
3. **Create template in `templates/`**: Extend `base/base.html`, use Bootstrap classes
4. **Route in `urls_ui.py`**: `path('yourpage/', views_ui.YourCreateView.as_view(), name='your-create')`

### Review Status Transitions (Enforced)
- **Database**: `Review` model has `status` choices: open, started, in_progress, approved, declined
- **Validation**: `views.py` includes `change_status()` action that validates allowed transitions
- **Never skip**: Can't jump from `open` to `approved`—must follow the lifecycle

---

## Integration Points & Dependencies

### External Integrations
- **ADO (Azure DevOps)**: `core/utils/ado_client.py` exists for future integration (feature: pull ADO workitem data into reviews)
- **Microsoft Entra ID**: Prepared for Level 3 (auth library commented out in requirements due to compatibility, will be re-enabled)

### Cross-Component Communication
- **Admin ↔ API**: Both read/write same database models
- **UI ↔ API**: Web forms POST to same endpoints as REST API
- **Signals ↔ Models**: Changes auto-logged via `simple_history` signals (no explicit calls needed)

### Django Middleware Chain
- `CORS` middleware enabled (for future React frontend)
- `HistoryRequestMiddleware` captures request context for audits
- `Guardian` middleware ready for permissions (not yet active)

---

## Setup Commands & Environment

### Key Environment Variables (.env)
```ini
DEBUG=True                           # False in production
SECRET_KEY=your-secret-here          # CHANGE before deploying
ALLOWED_HOSTS=localhost,127.0.0.1    # Add production domain

# PostgreSQL
DB_NAME=ssdlc_portal
DB_USER=postgres
DB_PASSWORD=postgres                 # Change if your DB password differs
DB_HOST=localhost
DB_PORT=5432

# CORS (for frontend)
CORS_ALLOWED_ORIGINS=http://localhost:3000,http://localhost:8000

# Level 3: Microsoft Auth (future)
MICROSOFT_CLIENT_ID=your-id
MICROSOFT_CLIENT_SECRET=your-secret
```

### Useful Commands
```bash
# Run tests
.\venv\Scripts\python.exe manage.py test core

# Create admin user
.\venv\Scripts\python.exe manage.py createsuperuser

# Reset password
.\venv\Scripts\python.exe manage.py changepassword username

# Django shell (for debugging)
.\venv\Scripts\python.exe manage.py shell

# Collect static files (for production)
.\venv\Scripts\python.exe manage.py collectstatic --noinput

# Check for issues
.\venv\Scripts\python.exe manage.py check

# Load test data
Get-Content scripts\load_test_data.py | .\venv\Scripts\python.exe manage.py shell
```

---

## Key Files for Different Tasks

| Task | Primary File | Secondary |
|------|-------------|-----------|
| Add model field | `core/models.py` | `core/serializers.py`, `core/admin.py` |
| Add API endpoint | `core/views.py` | `core/urls.py` |
| Add web form/page | `core/views_ui.py`, `templates/` | `core/forms.py`, `core/urls_ui.py` |
| Change validation | `core/models.py` (field validators) or `core/views.py` | `core/forms.py` |
| Update admin UI | `core/admin.py` | `core/models.py` |
| Fix security issue | `core/signals.py`, `ssdlc_project/settings.py` | `core/views.py` |

---

## Documentation Map (Read in This Order)

1. **This file** → Architecture + patterns
2. **Docs/LEVEL_2_QUICK_START.md** → Web UI walkthrough
3. **ssdlc_portal/IMPLEMENTATION_SUMMARY.md** → Deep architecture
4. **ssdlc_portal/QUICK_REFERENCE.md** → Quick API reference
5. **Code comments** → Docstrings in `models.py`, `views.py`, `admin.py`

---

## Common Pitfalls to Avoid

1. **Don't create AuditLog manually** → Use model signals (auto-handled)
2. **Don't edit migrations directly** → Regenerate with `makemigrations`
3. **Don't hardcode database queries** → Use ORM (models, querysets)
4. **Don't forget `.env` config** → Copy from `.env.example` first
5. **Don't skip creating SDLC phases** → Run `init_phases.py` after migrate
6. **Don't use integer IDs in routes** → All routes use UUIDs
7. **Don't bypass review status validation** → Use `change_status()` action

---

## Level 2 Web UI Details (Current)

- **18 Bootstrap templates** for full CRUD across all entities
- **14 Django views** handling project, feature, review, document management
- **6 forms** with validation (`ProjectForm`, `FeatureForm`, `ReviewForm`, etc.)
- **2 reporting views**: Review Matrix (Features × Phases grid), Team Dashboard (metrics)
- **Responsive design** (mobile, tablet, desktop)
- **Advanced filtering** (4+ filter types: by team, phase, status, project)

### Template Structure
- `base/base.html` → Master template (nav, footer, static assets)
- `projects/`, `features/`, `reviews/`, `documents/` → CRUD templates per entity
- `reports/` → Matrix and dashboard views

---

## Future Levels (Reference Only)

- **Level 3**: Microsoft Entra ID auth, RBAC, team-scoped permissions
- **Level 4**: Advanced reporting, notifications, CI/CD integration, custom workflows

Current focus: **Maintain and enhance Level 2** (web UI stability and feature additions)

---

**Last Updated**: March 2026  
**Project Root**: `d:\Source\Internal developement\Sync_SSDLC\`  
**App Root**: `d:\Source\Internal developement\Sync_SSDLC\ssdlc_portal\`
