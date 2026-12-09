# SSDLC Portal — Concise Re-documentation

Purpose: a compact, up-to-date reference for developers, admins and reviewers.

1) Quick summary
- Stack: Django 5, Django REST Framework, PostgreSQL, django-guardian, django-simple-history.
- App: `core` (models, API, web UI), project config in `ssdlc_project`.

2) Architecture (high level)
- Presentation: Django templates (web UI) + DRF endpoints under `/api/`.
- Business: `core` models, viewsets, forms, signals (audit).
- Data: PostgreSQL with UUID primary keys, `simple_history` for history tables.

3) Core models (one-line descriptions)
- `Team` — security teams (AppSec, VAPT, ...).
- `UserProfile` — 1:1 extension of Django `User` for role & team.
- `SDLCPhase` — ordered phases (Requirement → Maintenance).
- `Project` — product owning features; unique per (name, product_type).
- `Feature` — project feature; holds planned dates, status, URLs (JSON).
- `Review` — core entity: (Feature × Team × SDLCPhase), status lifecycle and timestamps.
- `Document` — uploaded file or external URL tied to `Review` or `Feature`.
- `AuditLog` — immutable audit trail for compliance queries.

4) Key behaviors & rules
- Unique constraint: one `Review` per (feature, team, sdlc_phase).
- Review status transitions enforced in API (`change_status` action).
- Documents saved to `media/documents/<review_id>/...` via `review_document_upload_path`.
- Signals auto-create `UserProfile`, delete document files on record deletion, and create audit logs for reviews.

5) API surface (high-value endpoints)
- Router base: `/api/` — viewsets registered: `teams`, `projects`, `features`, `sdlc-phases`, `reviews`, `users`.
- Notable custom actions:
  - `GET /api/projects/{id}/ssdlc_status/` — project completion metrics.
  - `GET /api/features/{id}/review_matrix/` — team × phase grid for a feature.
  - `PATCH /api/reviews/{id}/change_status/` — status validation and timestamps.
  - `GET /api/auth/me/` — current user profile payload.

6) Web UI (routes & flows)
- Auth: login/logout with `core.views_ui.CustomLoginView` and `templates/auth/login.html`.
- Dashboard: `/` shows KPIs, recent projects, pending/open reviews.
- CRUD: Projects, Features, Reviews and Documents via `core/views_ui` and templates under `templates/`.
- Reports: review matrix and team dashboard views.

7) Setup (quick)
```bash
cd ssdlc_portal
python -m venv venv
venv\Scripts\activate      # Windows
pip install -r requirements.txt
cp .env.example .env        # edit DB credentials
python manage.py migrate
python manage.py createsuperuser
python manage.py shell < scripts/init_phases.py
python manage.py runserver
```

8) Notable implementation notes (issues to watch)
- Some UI code refers to a `'pending'` review status; canonical choices use `'review'` — search `REVIEW_STATUS_CHOICES` and adjust UI if you rely on `pending`.
- `Feature.get_urls_list()` still splits strings; `Feature.urls` is stored as JSON in forms — prefer the JSON format.
- `DEBUG=False` in settings: during dev ensure `.env` sets `DEBUG=True` or runserver with proper local settings.

9) Recommended next doc actions
- Keep this concise file as the single-page quick reference for engineers.
- Expand into separate HOWTOs only when a developer asks (deploy, backup, RBAC integration).

---
Location: `ssdlc_portal/Doc/REDOCUMENTATION.md`
