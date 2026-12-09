# SSDLC Portal - Project Index & Navigation Guide

## 📋 Project Overview

**SSDLC Governance Portal** - A secure, centralized platform for security teams to track and manage security reviews across the software development lifecycle.

**Location:** `d:\Source\Internal developement\Sync-SSDLC\ssdlc_portal\`

**Current Status:** ✅ **LEVEL 1 COMPLETE** - Production-ready foundation

---

## 📚 Documentation Structure

### For Getting Started (Read in Order)
1. **README.md** - High-level overview and feature summary
2. **QUICK_REFERENCE.md** - 5-minute quick start guide
3. **LEVEL_1_SETUP.md** - Detailed setup instructions

### For Understanding the Architecture
1. **IMPLEMENTATION_SUMMARY.md** - What's been built and why
2. **../Detailed plan.md** - Complete requirements specification
3. **../architectureplan.md** - Flow diagrams and architecture

### Technical Reference
1. **Code comments** - In models.py, views.py, serializers.py
2. **Django admin interface** - Live reference at /admin/
3. **API endpoints** - Test at /api/

---

## �️ Developer Reference: BoldDesk Integration

If you need to modify the **BoldDesk Ticket Sync**, here is where the logic lives:

- **Background Job Structure**: [core/scheduler.py](core/scheduler.py) — Controls how the background task is registered and how it handles intervals.
- **Service Layer (Main Logic)**: [core/services/bolddesk_sync.py](core/services/bolddesk_sync.py) — **This is the main file**. It handles the API calls, field mapping, and project/alias resolution.
- **Status Sync (Signal)**: [core/signals.py](core/signals.py) — Contains the `sync_feature_status_to_bolddesk` listener that updates BoldDesk when a Feature status changes.
- **Data Models**: [core/models_bolddesk.py](core/models_bolddesk.py) — Defines the configuration (Schedule), Logs, and Mappings.
- **Admin Configuration**: [core/admin.py](core/admin.py) — Defines how the "Run Now" button and schedule settings appear in the Django Admin.


---

## �🚀 Quick Navigation

### Start Here
```
For Quick Setup:
  → QUICK_REFERENCE.md (5 min)
  → Run commands in section "Quick Start (5 minutes)"
  → Access admin at http://localhost:8000/admin/

For Detailed Setup:
  → LEVEL_1_SETUP.md (20 min)
  → Follow step-by-step instructions
  → Test all features
```

### Project Structure
```
ssdlc_portal/
├── 📖 Documentation Files
│   ├── README.md                     # Start here
│   ├── QUICK_REFERENCE.md           # 5-min setup
│   ├── LEVEL_1_SETUP.md             # Complete setup
│   └── IMPLEMENTATION_SUMMARY.md     # What's built
│
├── 🔧 Configuration
│   ├── manage.py                    # Django CLI
│   ├── requirements.txt             # Dependencies
│   ├── .env.example                 # Config template
│   ├── ssdlc_project/               # Django settings
│   │   ├── settings.py
│   │   ├── urls.py
│   │   ├── wsgi.py
│   │   └── asgi.py
│   │
├── 💾 Application Code
│   └── core/                        # Main app
│       ├── models.py                # 8 database models
│       ├── admin.py                 # Admin interface
│       ├── views.py                 # API ViewSets
│       ├── serializers.py           # DRF serializers
│       ├── urls.py                  # API routes
│       ├── signals.py               # Audit logging
│       └── migrations/              # DB migrations
│
└── 🛠️ Utilities
    └── scripts/
        ├── init_phases.py           # Initialize SDLC phases
        └── load_test_data.py        # Load sample data
```

---

## 🗂️ What Each File Does

### Documentation Files

| File | Purpose | Read Time |
|------|---------|-----------|
| **README.md** | Overview, tech stack, features, quick start | 5 min |
| **QUICK_REFERENCE.md** | Fast reference, common commands, troubleshooting | 10 min |
| **LEVEL_1_SETUP.md** | Complete setup guide, database, API examples | 20 min |
| **IMPLEMENTATION_SUMMARY.md** | Architecture details, data flow, design decisions | 15 min |

### Configuration Files

| File | Purpose |
|------|---------|
| **requirements.txt** | Python package dependencies |
| **.env.example** | Environment variable template |
| **manage.py** | Django management commands |
| **ssdlc_project/settings.py** | Django configuration (DB, auth, apps, etc.) |
| **ssdlc_project/urls.py** | URL routing (points to /api/) |

### Application Files

| File | Contains | Models/Classes |
|------|----------|----------------|
| **core/models.py** | Database models | User, UserProfile, Team, SDLCPhase, Project, Feature, Review, Document, AuditLog |
| **core/admin.py** | Admin interface | TeamAdmin, UserProfileAdmin, ProjectAdmin, etc. |
| **core/views.py** | API endpoints | TeamViewSet, ProjectViewSet, ReviewViewSet, etc. |
| **core/serializers.py** | API serializers | UserSerializer, ProjectSerializer, ReviewSerializer, etc. |
| **core/urls.py** | API routing | Router registration and custom endpoints |
| **core/signals.py** | Automation | Auto-create profiles, audit logging |

### Script Files

| File | Purpose |
|------|---------|
| **scripts/init_phases.py** | Creates 6 standard SDLC phases |
| **scripts/load_test_data.py** | Loads sample teams, projects, features, reviews |

---

## 📊 Database Models Overview

### 8 Models Total

```
┌─ Core Entities ─────────────────────────────┐
│                                             │
│  1. User              (Django built-in)     │
│  2. UserProfile       (Role + Team)         │
│  3. Team              (AppSec, Network...)  │
│  4. SDLCPhase         (6 phases ordered)    │
│  5. Project           (Product/Project)     │
│  6. Feature           (Feature in project)  │
│  7. Review            (Core: Team×Feature   │
│                        ×Phase review)       │
│  8. Document          (File attachment)     │
│                                             │
│  + AuditLog           (Immutable trail)     │
└─────────────────────────────────────────────┘
```

### Key Features
- ✅ UUID primary keys
- ✅ Automatic timestamps
- ✅ Status tracking with transitions
- ✅ Audit trail via SimpleHistory
- ✅ Document attachment
- ✅ User role assignment
- ✅ Team membership
- ✅ Comprehensive admin interface

---

## 🔌 API Endpoints Summary

### Base URL
`http://localhost:8000/api/`

### Endpoint Categories

**Teams:**
```
GET    /teams/              # List all teams
POST   /teams/              # Create team
GET    /teams/{id}/         # Get team details
PUT    /teams/{id}/         # Update team
PATCH  /teams/{id}/         # Partial update
DELETE /teams/{id}/         # Delete team
GET    /teams/{id}/members/ # Get team members
```

**Projects:**
```
GET    /projects/                   # List projects
POST   /projects/                   # Create project
GET    /projects/{id}/              # Project details
GET    /projects/{id}/features/     # Features in project
GET    /projects/{id}/ssdlc_status/ # Completion status
```

**Features:**
```
GET    /features/                   # List features
POST   /features/                   # Create feature
GET    /features/{id}/              # Feature details
GET    /features/{id}/reviews/      # Reviews for feature
GET    /features/{id}/review_matrix/ # Team×Phase grid
```

**Reviews (Core):**
```
GET    /reviews/                    # List reviews
POST   /reviews/                    # Create review
GET    /reviews/{id}/               # Review details
PUT    /reviews/{id}/               # Update review
PATCH  /reviews/{id}/change_status/ # Change status
```

**Other:**
```
GET    /sdlc-phases/  # All SDLC phases
GET    /users/        # All users
GET    /auth/me/      # Current user
```

---

## 🎯 Implementation Roadmap

### ✅ Level 1: Basic App Creation with Database Setup
**Status:** COMPLETE

What was built:
- Django 5.0 project with PostgreSQL
- 8 database models with relationships
- Django admin interface
- REST API with DRF
- Automatic audit logging
- Status lifecycle management
- Document attachment system

Files involved:
- `ssdlc_project/settings.py` - Django configuration
- `core/models.py` - All database models
- `core/admin.py` - Admin interface (1000+ lines)
- `core/views.py` - API ViewSets with custom actions
- `core/serializers.py` - API serializers
- Full documentation

### 🔄 Level 2: Adding Requirement Features (Basic Level)
**Status:** PENDING

Will include:
- Web UI templates for CRUD
- Feature listing and filtering
- Dashboard/status views
- User-friendly forms
- Image/document preview

### 🔄 Level 3: Authentication & Authorization
**Status:** PENDING

Will include:
- Microsoft Entra ID integration
- OAuth2/OIDC flow
- Role-based access control (RBAC)
- Team-scoped permissions
- Session management

### 🔄 Level 4: Complete Feature Implementation
**Status:** PENDING

Will include:
- Advanced reporting
- Notification system
- Custom workflows
- CI/CD integration
- Analytics dashboard

---

## 🏃 Getting Started (5 Steps)

### Step 1: Read Documentation (Choose Your Path)
```
Quick (5 min):  QUICK_REFERENCE.md
Standard (20 min): LEVEL_1_SETUP.md
Deep (1 hour): IMPLEMENTATION_SUMMARY.md + code comments
```

### Step 2: Setup Environment
```bash
cd ssdlc_portal
python -m venv venv
venv\Scripts\activate  # Windows
pip install -r requirements.txt
```

### Step 3: Configure Database
```bash
cp .env.example .env
# Edit .env - set DB credentials
createdb ssdlc_portal
python manage.py migrate
```

### Step 4: Create Admin User
```bash
python manage.py createsuperuser
# Follow prompts
```

### Step 5: Initialize & Run
```bash
python manage.py shell < scripts/init_phases.py
python manage.py runserver
# Visit http://localhost:8000/admin/
```

---

## 🔍 Finding What You Need

### "How do I..."

| Task | Location | File |
|------|----------|------|
| Set up the project? | QUICK_REFERENCE.md or LEVEL_1_SETUP.md | - |
| Understand the architecture? | IMPLEMENTATION_SUMMARY.md | - |
| Access the admin? | http://localhost:8000/admin/ | - |
| Test the API? | LEVEL_1_SETUP.md (API Usage Examples) | - |
| See the database schema? | IMPLEMENTATION_SUMMARY.md | core/models.py |
| Understand a model? | Docstring in core/models.py | - |
| Use the admin interface? | core/admin.py | - |
| Add a new API endpoint? | core/views.py | - |
| Add a new serializer? | core/serializers.py | - |
| Create database migrations? | Terminal: makemigrations | - |
| Load sample data? | scripts/load_test_data.py | - |
| Troubleshoot? | QUICK_REFERENCE.md (Troubleshooting) | - |

---

## 📈 Current Implementation Status

### Completed ✅

**Database (8 Models)**
- [x] User (Django built-in)
- [x] UserProfile (roles, teams)
- [x] Team (security teams)
- [x] SDLCPhase (6 phases)
- [x] Project (products)
- [x] Feature (features)
- [x] Review (core: team×feature×phase)
- [x] Document (attachments)
- [x] AuditLog (compliance trail)

**Admin Interface**
- [x] Rich admin panels
- [x] Status indicators
- [x] History tracking
- [x] User management
- [x] Filtering and search
- [x] Read-only audit logs

**REST API**
- [x] All CRUD endpoints
- [x] Custom actions
- [x] Status transitions
- [x] Filtering and search
- [x] Pagination

**Automation**
- [x] Auto-create profiles
- [x] Auto-audit-log changes
- [x] Status validation
- [x] Timestamp capture

**Documentation**
- [x] README.md (overview)
- [x] QUICK_REFERENCE.md (fast setup)
- [x] LEVEL_1_SETUP.md (complete setup)
- [x] IMPLEMENTATION_SUMMARY.md (architecture)
- [x] Code comments (docstrings)

### Coming Soon 🔄

- [ ] Web UI (Level 2)
- [ ] Microsoft Login (Level 3)
- [ ] RBAC (Level 3)
- [ ] Reporting (Level 4)
- [ ] Notifications (Level 4)

---

## 🆘 Need Help?

### Quick Issues

**"I can't connect to the database"**
→ See QUICK_REFERENCE.md → Troubleshooting

**"How do I run the server?"**
→ See QUICK_REFERENCE.md → Quick Start

**"What's the database schema?"**
→ See IMPLEMENTATION_SUMMARY.md → Database Design

**"How do I test the API?"**
→ See LEVEL_1_SETUP.md → API Usage Examples

### Getting Deeper

**Understanding the code?**
→ Read code comments in:
- `core/models.py` - Model explanations
- `core/views.py` - ViewSet documentation
- `core/admin.py` - Admin configuration

**Learning Django?**
→ https://docs.djangoproject.com/

**Learning DRF?**
→ https://www.django-rest-framework.org/

---

## 📋 Checklist: Is Level 1 Ready?

- [x] Django project created
- [x] PostgreSQL configured
- [x] 8 models implemented
- [x] Admin interface built
- [x] REST API implemented
- [x] Audit logging working
- [x] Status transitions validated
- [x] Document attachment ready
- [x] Scripts for initialization ready
- [x] All documentation written
- [x] API endpoints tested
- [x] Database schema optimized
- [x] Code well-documented

✅ **LEVEL 1 IS PRODUCTION-READY**

---

## 🚀 Next Steps

### For Development Team
1. Complete LEVEL_1_SETUP.md
2. Get it running locally
3. Test all endpoints
4. Familiarize with codebase
5. Request Level 2 requirements

### For Deployment
1. Set DEBUG=False
2. Configure ALLOWED_HOSTS
3. Use strong SECRET_KEY
4. Setup PostgreSQL backup
5. Configure logging
6. Setup SSL/TLS

### For Enhancement
1. Read IMPLEMENTATION_SUMMARY.md
2. Understand data flow
3. Review database schema
4. Study API structure
5. Plan Level 2 frontend

---

## 📞 Document Quick Links

| Need | Document | Time |
|------|----------|------|
| Quick setup | QUICK_REFERENCE.md | 5 min |
| Complete setup | LEVEL_1_SETUP.md | 20 min |
| What's built | IMPLEMENTATION_SUMMARY.md | 15 min |
| Project info | README.md | 5 min |
| Requirements | ../Detailed plan.md | 30 min |
| Architecture | ../architectureplan.md | 10 min |

---

## ✨ Summary

**SSDLC Portal Level 1 is COMPLETE and READY for:**
- ✅ Local development
- ✅ Team testing
- ✅ Staging deployment
- ✅ Production deployment (with config)

**Framework:** Django 5.0 + PostgreSQL + DRF

**Models:** 8 core entities + audit trail

**Status:** Production-ready foundation

**Next:** Level 2 (Web UI)

---

*Project Index Last Updated: January 2026*
*Current Implementation: Level 1 (Complete)*
*Lines of Code: 3000+ (models, admin, API, docs)*
