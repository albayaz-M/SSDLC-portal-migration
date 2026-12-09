# SSDLC Portal - Complete Architecture & Endpoints Documentation

**Project**: SSDLC Governance Portal  
**Version**: Level 1 (Complete)  
**Technology Stack**: Django 5.0 + PostgreSQL + Django REST Framework  
**Status**: Production-Ready Foundation  
**Last Updated**: February 2026

---

## Table of Contents

1. [System Architecture Overview](#system-architecture-overview)
2. [Data Flow Diagram](#data-flow-diagram)
3. [Database Schema](#database-schema)
4. [API Endpoints](#api-endpoints)
5. [Web UI Routes](#web-ui-routes)
6. [System Components](#system-components)
7. [User Flows](#user-flows)
8. [Security & Audit Trail](#security--audit-trail)

---

## System Architecture Overview

### High-Level Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         CLIENT LAYER                               │
├──────────────────────────┬──────────────────────────────────────────┤
│   Web Browser UI         │   API Clients (Mobile, External)         │
│   Django Templates       │   REST Endpoints                         │
│   HTML/CSS/JavaScript    │   JSON Over HTTPS                        │
└──────────────┬───────────┴──────────────────────────┬───────────────┘
               │                                      │
               │ HTTP/HTTPS                           │ HTTP/HTTPS
               │                                      │
┌──────────────▼──────────────────────────────────────▼───────────────┐
│                      APPLICATION LAYER                              │
├──────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  Django 5.0 Framework                                               │
│  ├─ URL Router (urls.py)                                            │
│  ├─ View Layer (views.py, views_ui.py)                              │
│  ├─ Serializers (serializers.py)                                    │
│  ├─ Models (models.py)                                              │
│  ├─ Authentication & Permissions (Django Auth)                      │
│  ├─ Signals & Audit (signals.py)                                    │
│  └─ Admin Interface (admin.py)                                      │
│                                                                      │
│  Django REST Framework                                              │
│  ├─ ViewSets for RESTful API                                        │
│  ├─ Pagination & Filtering                                          │
│  ├─ Status Code Handling                                            │
│  └─ Error Responses                                                 │
│                                                                      │
└────────────────────┬─────────────────────────────────────────────────┘
                     │
                     │ ORM (Object-Relational Mapping)
                     │ Django QuerySet API
                     │
┌────────────────────▼─────────────────────────────────────────────────┐
│                      DATA LAYER                                      │
├──────────────────────────────────────────────────────────────────────┤
│                                                                      │
│  PostgreSQL Database                                                │
│  ├─ 8 Core Models with Relationships                                │
│  ├─ Historical Records (SimpleHistory)                              │
│  ├─ Audit Logs (Immutable Trail)                                    │
│  ├─ Indexes for Performance                                         │
│  └─ Constraints & Validations                                       │
│                                                                      │
│  Media Storage                                                      │
│  └─ File Storage (documents/)                                       │
│                                                                      │
└──────────────────────────────────────────────────────────────────────┘
```

### Architecture Layers

#### 1. **Presentation Layer** (Client)
- **Web UI**: Django templates with HTML/CSS/JavaScript
- **API Consumers**: Mobile apps, external integrations
- **Admin Interface**: Built-in Django admin at `/admin/`

#### 2. **Application Layer** (Django Backend)
- **URL Routing**: Direct HTTP requests to appropriate views
- **Views**: Process requests and return responses
- **Serializers**: Convert between Python objects and JSON
- **Authentication**: Django session-based + token auth ready
- **Permissions**: Permission checks at view/object level

#### 3. **Business Logic Layer**
- **Models**: Database models with business logic
- **Signals**: Auto-trigger actions (create profiles, audit logs)
- **Validators**: Ensure data integrity
- **Status Transitions**: Validate review state changes

#### 4. **Data Access Layer** (ORM)
- **Django ORM**: Query builder with automatic SQL generation
- **Relationships**: Foreign keys, one-to-one, many-to-many
- **Queries**: Optimized database queries with caching

#### 5. **Storage Layer**
- **PostgreSQL**: Relational data storage
- **File System**: Document storage with UUID-based paths
- **Historical Records**: SimpleHistory for audit trail

---

## Data Flow Diagram

### Complete Request-Response Cycle

```
┌─────────────────────────────────────────────────────────────────────┐
│  USER (Browser/API Client)                                          │
└────────────────────┬────────────────────────────────────────────────┘
                     │
                     │ HTTP Request
                     │ GET /api/projects/
                     │ or
                     │ POST /reviews/
                     ▼
┌─────────────────────────────────────────────────────────────────────┐
│  URL ROUTER (urls.py)                                               │
│  - Match URL pattern to view                                        │
│  - Extract path parameters                                          │
└────────────────────┬────────────────────────────────────────────────┘
                     │
                     │ Route to appropriate ViewSet/View
                     ▼
┌─────────────────────────────────────────────────────────────────────┐
│  MIDDLEWARE & AUTHENTICATION                                        │
│  - Check if user is authenticated                                   │
│  - Verify permissions                                               │
│  - Extract user from request                                        │
└────────────────────┬────────────────────────────────────────────────┘
                     │
                     ▼ (If authorized)
┌─────────────────────────────────────────────────────────────────────┐
│  VIEW / VIEWSET                                                     │
│  - Handle GET, POST, PUT, PATCH, DELETE                             │
│  - Apply filters and search                                         │
│  - Call business logic                                              │
└────────────────────┬────────────────────────────────────────────────┘
                     │
                     │ Query data
                     ▼
┌─────────────────────────────────────────────────────────────────────┐
│  MODELS & ORM                                                       │
│  - Execute database queries                                         │
│  - Run model validators                                             │
│  - Trigger model signals                                            │
└────────────────────┬────────────────────────────────────────────────┘
                     │
                     │ SQL Query
                     ▼
┌─────────────────────────────────────────────────────────────────────┐
│  DATABASE (PostgreSQL)                                              │
│  - Retrieve/store data                                              │
│  - Apply constraints                                                │
└────────────────────┬────────────────────────────────────────────────┘
                     │
                     │ Query Result
                     ▼
┌─────────────────────────────────────────────────────────────────────┐
│  SIGNALS (Auto-trigger actions)                                     │
│  - Create UserProfile on user creation                              │
│  - Log changes to AuditLog                                          │
└────────────────────┬────────────────────────────────────────────────┘
                     │
                     ▼
┌─────────────────────────────────────────────────────────────────────┐
│  SERIALIZER                                                         │
│  - Convert Python objects to JSON                                   │
│  - Include related objects (nested serialization)                   │
│  - Apply field-level validation                                     │
└────────────────────┬────────────────────────────────────────────────┘
                     │
                     │ JSON Response
                     ▼
┌─────────────────────────────────────────────────────────────────────┐
│  HTTP RESPONSE                                                      │
│  - 200 OK                                                           │
│  - 201 Created (for POST)                                           │
│  - 400 Bad Request (validation errors)                              │
│  - 401 Unauthorized                                                 │
│  - 403 Forbidden                                                    │
│  - 404 Not Found                                                    │
│  - 500 Server Error                                                 │
└────────────────────┬────────────────────────────────────────────────┘
                     │
                     │ JSON/HTML Response
                     ▼
┌─────────────────────────────────────────────────────────────────────┐
│  CLIENT (Browser/App)                                               │
│  - Display data                                                     │
│  - Handle errors                                                    │
└─────────────────────────────────────────────────────────────────────┘
```

### Review Creation Data Flow (Detailed Example)

```
User selects Feature + Team + Phase
         │
         ▼ Submit form
Create Review Request
         │
         ▼
Validate: Review doesn't already exist for this combination
         │
         ▼
Create Review object with:
- feature_id
- team_id
- sdlc_phase_id
- status = 'open'
- created_at = now()
         │
         ▼ Save to Database
Review model triggers signal
         │
         ├─→ Create AuditLog entry
         │   - action: 'created'
         │   - entity_type: 'review'
         │   - performed_by: current_user
         │
         ▼
Review object saved
         │
         ▼ Serialize
Include related data:
- feature: { id, name, project }
- team: { id, name }
- sdlc_phase: { id, name, order_index }
         │
         ▼
JSON Response with 201 Created
         │
         ▼
Client displays: "Review created successfully"
```

---

## Database Schema

### Entity Relationship Diagram

```
┌──────────────┐
│ User (Django)│────────────────┐
└──────────────┘                 │
       │                         │
       │ 1:1                     │
       ▼                         │
┌──────────────────────┐         │
│ UserProfile          │         │
│ - role               │         │
│ - team_id            │         │
│ - is_active          │         │ created_by
│ - created_at         │         │ assigned_to
└──────────┬───────────┘         │
           │ N:1 Team            │
           │                     │
           ▼                     │
    ┌────────────┐               │
    │   Team     │◄──────────────┘
    │ - name     │
    │ - strength │
    │ - role_    │
    │   desc...  │
    └────┬───────┘
         │
         │ 1:N (reviews)
         │
         ▼
    ┌────────────────────────────┐
    │      Review (CORE)         │
    │ - feature_id  ─────────┐   │
    │ - team_id  ────┐       │   │
    │ - sdlc_phase_id────┐   │   │
    │ - status           │   │   │
    │ - input_details    │   │   │
    │ - result_summary   │   │   │
    │ - created_by_id    │   │   │
    │ - assigned_to_id   │   │   │
    │ - created_at       │   │   │
    │ - updated_at       │   │   │
    └─────┬──────────────┘   │   │
          │ N:1              │   │
          │                  │   │
          ├──────────────────┘   │
          │ Feature               │
          │                       │
          ├──────────────────────┘
          │ Project
          │
          ▼
    ┌────────────┐
    │  Feature   │
    │ - project_ │
    │   id       │
    │ - name     │
    │ - status   │
    │ - type     │
    │ - severity │
    │ - timeline │
    │ - urls     │
    └────┬───────┘
         │ N:1
         ▼
    ┌────────────┐
    │  Project   │
    │ - name     │
    │ - type     │
    │ - urls     │
    │ - owner_id │
    └────────────┘

    ┌──────────────┐
    │  SDLCPhase   │
    │ - name       │
    │ - order_     │
    │   index      │
    └──────────────┘

    ┌──────────────┐
    │  Document    │
    │ - review_id  │
    │ - feature_id │
    │ - file_path  │
    │ - type       │
    └──────────────┘

    ┌──────────────────┐
    │  AuditLog        │
    │ - entity_type    │
    │ - entity_id      │
    │ - action         │
    │ - performed_by   │
    │ - performed_at   │
    └──────────────────┘
```

### Models Summary

| Model | Purpose | Key Fields | Relationships |
|-------|---------|------------|---------------|
| **User** | Django auth user | username, email, password | OneToOne → UserProfile |
| **UserProfile** | Extended user data | role, team, is_active | ForeignKey → Team, User |
| **Team** | Security teams | name, strength, role_desc | OneToMany → Reviews, Members |
| **SDLCPhase** | Lifecycle phases | name, order_index | OneToMany → Reviews |
| **Project** | Products/Projects | name, type, urls, owner | OneToMany → Features |
| **Feature** | Features in projects | name, status, type, severity | ForeignKey → Project, OneToMany → Reviews |
| **Review** | Core review entity | feature, team, phase, status | ForeignKey → Feature, Team, Phase |
| **Document** | Attached files | file_path, type, review_id | ForeignKey → Review, Feature |
| **AuditLog** | Compliance trail | entity_type, action, performer | ForeignKey → User |

---

## API Endpoints

### Base Configuration

**Base URL**: `http://localhost:8000/api/`

**Authentication**: Django session-based (login required)

**Response Format**: JSON

**Pagination**: 20 results per page (configurable)

---

### Team Endpoints

#### 1. **List All Teams**
- **Endpoint**: `GET /api/teams/`
- **Description**: Retrieve all active security teams
- **Authentication**: Required
- **Query Parameters**:
  - `search`: Search by name or description
  - `ordering`: Order by name or created_at
- **Response**: 
```json
{
  "count": 5,
  "next": null,
  "previous": null,
  "results": [
    {
      "id": "550e8400-e29b-41d4-a716-446655440000",
      "name": "AppSec Team",
      "description": "Application Security",
      "strength": 8,
      "role_description": "Reviews application security requirements",
      "is_active": true,
      "member_count": 8,
      "created_at": "2026-01-15T10:30:00Z",
      "updated_at": "2026-01-15T10:30:00Z"
    }
  ]
}
```

#### 2. **Create Team**
- **Endpoint**: `POST /api/teams/`
- **Description**: Create a new security team
- **Authentication**: Required
- **Request Body**:
```json
{
  "name": "Network Security",
  "description": "Network and infrastructure security",
  "strength": 5,
  "role_description": "Performs network security reviews"
}
```
- **Response**: 201 Created + created team object

#### 3. **Get Team Details**
- **Endpoint**: `GET /api/teams/{id}/`
- **Description**: Get specific team information
- **Authentication**: Required
- **Response**: Team object with all details

#### 4. **Update Team**
- **Endpoint**: `PUT /api/teams/{id}/`
- **Description**: Full update of team (requires all fields)
- **Authentication**: Required
- **Request Body**: Complete team object

#### 5. **Partial Update Team**
- **Endpoint**: `PATCH /api/teams/{id}/`
- **Description**: Partial update of team (only changed fields)
- **Authentication**: Required
- **Request Body**: Only fields to update
```json
{
  "strength": 10,
  "is_active": false
}
```

#### 6. **Delete Team**
- **Endpoint**: `DELETE /api/teams/{id}/`
- **Description**: Soft delete team (sets is_active=false)
- **Authentication**: Required
- **Response**: 204 No Content

#### 7. **Get Team Members**
- **Endpoint**: `GET /api/teams/{id}/members/`
- **Description**: Get all members of a team
- **Authentication**: Required
- **Response**: Array of UserProfile objects
```json
{
  "count": 3,
  "results": [
    {
      "id": "uuid",
      "user": { "id": 1, "username": "user1", "email": "user1@example.com" },
      "role": "reviewer",
      "role_display": "Reviewer",
      "team_name": "AppSec Team",
      "is_active": true
    }
  ]
}
```

---

### Project Endpoints

#### 1. **List All Projects**
- **Endpoint**: `GET /api/projects/`
- **Description**: Retrieve all active projects
- **Authentication**: Required
- **Query Parameters**:
  - `product_type`: Filter by type (saas, web, mobile, etc.)
  - `owner`: Filter by owner ID
  - `search`: Search by name or description
  - `ordering`: Order by name, created_at
- **Response**: Paginated list of projects

#### 2. **Create Project**
- **Endpoint**: `POST /api/projects/`
- **Description**: Create new project
- **Authentication**: Required
- **Request Body**:
```json
{
  "name": "Mobile Banking App",
  "product_type": "mobile",
  "description": "Banking application for iOS and Android",
  "urls": "https://prod.example.com, https://staging.example.com",
  "owner_id": 1
}
```

#### 3. **Get Project Details**
- **Endpoint**: `GET /api/projects/{id}/`
- **Description**: Get specific project information
- **Authentication**: Required

#### 4. **Update Project**
- **Endpoint**: `PUT /api/projects/{id}/` or `PATCH /api/projects/{id}/`
- **Description**: Update project details
- **Authentication**: Required

#### 5. **Delete Project**
- **Endpoint**: `DELETE /api/projects/{id}/`
- **Description**: Delete project
- **Authentication**: Required

#### 6. **Get Project Features**
- **Endpoint**: `GET /api/projects/{id}/features/`
- **Description**: Get all features in a project
- **Authentication**: Required
- **Response**: Array of features with their status

#### 7. **Get SSDLC Status**
- **Endpoint**: `GET /api/projects/{id}/ssdlc_status/`
- **Description**: Get completion status of all reviews in project
- **Authentication**: Required
- **Response**:
```json
{
  "project_id": "uuid",
  "project_name": "Mobile Banking App",
  "total_features": 5,
  "features_status": [
    {
      "feature_id": "uuid",
      "feature_name": "Login Feature",
      "approved_reviews": 3,
      "total_reviews": 6,
      "completion_percentage": 50.0
    }
  ]
}
```

---

### Feature Endpoints

#### 1. **List All Features**
- **Endpoint**: `GET /api/features/`
- **Description**: Retrieve all active features
- **Authentication**: Required
- **Query Parameters**:
  - `project`: Filter by project ID
  - `status`: Filter by status (draft, in_progress, released, etc.)
  - `search`: Search by name or description
- **Response**: Paginated list of features

#### 2. **Create Feature**
- **Endpoint**: `POST /api/features/`
- **Description**: Create new feature in a project
- **Authentication**: Required
- **Request Body**:
```json
{
  "project": "project-uuid",
  "name": "Two-Factor Authentication",
  "description": "Implement 2FA using TOTP",
  "status": "draft",
  "feature_type": "Feature",
  "severity": "High",
  "planned_start_date": "2026-02-01T00:00:00Z",
  "planned_release_date": "2026-03-15T00:00:00Z",
  "urls": ["https://jira.example.com/PROJ-123"]
}
```

#### 3. **Get Feature Details**
- **Endpoint**: `GET /api/features/{id}/`
- **Description**: Get specific feature with all details
- **Authentication**: Required

#### 4. **Update Feature**
- **Endpoint**: `PUT /api/features/{id}/` or `PATCH /api/features/{id}/`
- **Description**: Update feature
- **Authentication**: Required

#### 5. **Delete Feature**
- **Endpoint**: `DELETE /api/features/{id}/`
- **Description**: Delete feature
- **Authentication**: Required

#### 6. **Get Feature Reviews**
- **Endpoint**: `GET /api/features/{id}/reviews/`
- **Description**: Get all reviews for a feature (Team × Phase matrix)
- **Authentication**: Required
- **Response**: Array of all reviews with status

#### 7. **Get Review Matrix**
- **Endpoint**: `GET /api/features/{id}/review_matrix/`
- **Description**: Get team-phase review matrix for visualization
- **Authentication**: Required
- **Response**:
```json
{
  "feature_id": "uuid",
  "feature_name": "Two-Factor Authentication",
  "reviews": [
    {
      "team_name": "AppSec Team",
      "phase_name": "Design",
      "status": "approved"
    },
    {
      "team_name": "AppSec Team",
      "phase_name": "Development",
      "status": "in_progress"
    },
    {
      "team_name": "Network Team",
      "phase_name": "Design",
      "status": "open"
    }
  ]
}
```

---

### SDLC Phase Endpoints

#### 1. **List All Phases**
- **Endpoint**: `GET /api/sdlc-phases/`
- **Description**: Get all SDLC phases in order
- **Authentication**: Required
- **Response**:
```json
{
  "count": 6,
  "results": [
    {
      "id": "uuid",
      "name": "Requirement",
      "order_index": 1,
      "description": "Requirements gathering and analysis",
      "is_active": true,
      "created_at": "2026-01-01T00:00:00Z",
      "updated_at": "2026-01-01T00:00:00Z"
    },
    {
      "id": "uuid",
      "name": "Design",
      "order_index": 2,
      "description": "Architecture and design phase",
      "is_active": true,
      "created_at": "2026-01-01T00:00:00Z",
      "updated_at": "2026-01-01T00:00:00Z"
    },
    {
      "id": "uuid",
      "name": "Development",
      "order_index": 3,
      "description": "Code development phase",
      "is_active": true,
      "created_at": "2026-01-01T00:00:00Z",
      "updated_at": "2026-01-01T00:00:00Z"
    },
    {
      "id": "uuid",
      "name": "Testing",
      "order_index": 4,
      "description": "Quality assurance and testing",
      "is_active": true,
      "created_at": "2026-01-01T00:00:00Z",
      "updated_at": "2026-01-01T00:00:00Z"
    },
    {
      "id": "uuid",
      "name": "Deployment",
      "order_index": 5,
      "description": "Production deployment",
      "is_active": true,
      "created_at": "2026-01-01T00:00:00Z",
      "updated_at": "2026-01-01T00:00:00Z"
    },
    {
      "id": "uuid",
      "name": "Maintenance",
      "order_index": 6,
      "description": "Post-deployment maintenance",
      "is_active": true,
      "created_at": "2026-01-01T00:00:00Z",
      "updated_at": "2026-01-01T00:00:00Z"
    }
  ]
}
```

#### 2. **Create Phase**
- **Endpoint**: `POST /api/sdlc-phases/`
- **Description**: Create new SDLC phase
- **Authentication**: Required (Admin only)

#### 3. **Get Phase Details**
- **Endpoint**: `GET /api/sdlc-phases/{id}/`
- **Description**: Get specific phase
- **Authentication**: Required

#### 4. **Update Phase**
- **Endpoint**: `PUT/PATCH /api/sdlc-phases/{id}/`
- **Description**: Update phase
- **Authentication**: Required (Admin only)

#### 5. **Delete Phase**
- **Endpoint**: `DELETE /api/sdlc-phases/{id}/`
- **Description**: Delete phase
- **Authentication**: Required (Admin only)

---

### Review Endpoints (Core)

#### 1. **List All Reviews**
- **Endpoint**: `GET /api/reviews/`
- **Description**: Get all reviews with filtering
- **Authentication**: Required
- **Query Parameters**:
  - `feature`: Filter by feature ID
  - `team`: Filter by team ID
  - `status`: Filter by status
  - `search`: Search by comments
- **Response**: Paginated list of reviews

#### 2. **Create Review**
- **Endpoint**: `POST /api/reviews/`
- **Description**: Create new review for a feature-team-phase combination
- **Authentication**: Required
- **Request Body**:
```json
{
  "feature": "feature-uuid",
  "team": "team-uuid",
  "sdlc_phase": "phase-uuid",
  "input_details": "Initial review checklist completed",
  "result_summary": "",
  "status": "open",
  "comments": "",
  "created_by": 1,
  "assigned_to": 2
}
```
- **Validation**: Ensures unique (feature, team, phase) combination

#### 3. **Get Review Details**
- **Endpoint**: `GET /api/reviews/{id}/`
- **Description**: Get complete review information
- **Authentication**: Required
- **Response**:
```json
{
  "id": "uuid",
  "feature": "feature-uuid",
  "feature_name": "Two-Factor Authentication",
  "team": "team-uuid",
  "team_name": "AppSec Team",
  "sdlc_phase": "phase-uuid",
  "phase_name": "Design",
  "input_details": "Security requirements reviewed",
  "result_summary": "Design meets security standards",
  "status": "approved",
  "status_display": "Approved",
  "comments": "Good threat model",
  "created_by": 1,
  "created_by_name": "John Doe",
  "assigned_to": 2,
  "assigned_to_name": "Jane Smith",
  "is_active": true,
  "created_at": "2026-01-20T10:00:00Z",
  "updated_at": "2026-01-25T14:30:00Z",
  "started_at": "2026-01-20T11:00:00Z",
  "completed_at": "2026-01-25T14:30:00Z",
  "approved_at": "2026-01-25T14:30:00Z"
}
```

#### 4. **Update Review**
- **Endpoint**: `PUT /api/reviews/{id}/` or `PATCH /api/reviews/{id}/`
- **Description**: Update review details
- **Authentication**: Required
- **Request Body**: Fields to update
```json
{
  "input_details": "Updated review details",
  "result_summary": "All requirements met",
  "comments": "Updated comments"
}
```

#### 5. **Delete Review**
- **Endpoint**: `DELETE /api/reviews/{id}/`
- **Description**: Delete review
- **Authentication**: Required

#### 6. **Change Review Status** ⭐ Custom Action
- **Endpoint**: `PATCH /api/reviews/{id}/change_status/`
- **Description**: Transition review to new status with validation
- **Authentication**: Required
- **Request Body**:
```json
{
  "status": "in_progress"
}
```
- **Valid Transitions**:
  - `open` → `started`, `in_progress`
  - `started` → `in_progress`
  - `in_progress` → `approved`, `declined`
  - `approved` → (terminal)
  - `declined` → `in_progress`
- **Response**: Updated review object

#### 7. **Get Review Documents** (Implied)
- **Related Endpoint**: `GET /api/reviews/{id}/` includes documents array

---

### User Endpoints

#### 1. **List All Users**
- **Endpoint**: `GET /api/users/`
- **Description**: Get all active users
- **Authentication**: Required
- **Query Parameters**:
  - `search`: Search by username or email
  - `ordering`: Order by username or email
- **Response**:
```json
{
  "count": 15,
  "results": [
    {
      "id": 1,
      "username": "john_doe",
      "email": "john@example.com",
      "first_name": "John",
      "last_name": "Doe",
      "full_name": "John Doe",
      "is_active": true
    }
  ]
}
```

#### 2. **Get User Details**
- **Endpoint**: `GET /api/users/{id}/`
- **Description**: Get specific user information
- **Authentication**: Required

#### 3. **Get All User Profiles**
- **Endpoint**: `GET /api/users/profiles/`
- **Description**: Get all user profiles with roles
- **Authentication**: Required
- **Response**: Array of UserProfile objects with role and team info

#### 4. **Get User Profile**
- **Endpoint**: `GET /api/users/{id}/profile/`
- **Description**: Get profile for specific user
- **Authentication**: Required
- **Response**:
```json
{
  "id": "uuid",
  "user": {
    "id": 1,
    "username": "john_doe",
    "email": "john@example.com",
    "full_name": "John Doe"
  },
  "role": "reviewer",
  "role_display": "Reviewer",
  "team": "team-uuid",
  "team_name": "AppSec Team",
  "is_active": true,
  "created_at": "2026-01-01T00:00:00Z",
  "updated_at": "2026-01-01T00:00:00Z"
}
```

---

### Authentication Endpoints

#### 1. **Get Current User**
- **Endpoint**: `GET /api/auth/me/`
- **Description**: Get logged-in user's profile information
- **Authentication**: Required
- **Response**: UserProfile object for authenticated user

---

### Document Endpoints (Implied)

#### 1. **Upload Document** (Web UI)
- **Endpoint**: `POST /reviews/{review_id}/documents/upload/`
- **Description**: Upload file to review
- **Authentication**: Required

#### 2. **Delete Document** (Web UI)
- **Endpoint**: `DELETE /documents/{document_id}/delete/`
- **Description**: Remove document
- **Authentication**: Required

#### 3. **Download Document** (Web UI)
- **Endpoint**: `GET /documents/{document_id}/download/`
- **Description**: Download file
- **Authentication**: Required

---

## Web UI Routes

### Authentication Routes

| Route | Method | View | Description |
|-------|--------|------|-------------|
| `/login/` | GET/POST | CustomLoginView | Login page |
| `/logout/` | GET/POST | CustomLogoutView | Logout and redirect |

### Dashboard & Home

| Route | Method | View | Description |
|-------|--------|------|-------------|
| `/` | GET | home | Main dashboard with statistics |

### Project Management Routes

| Route | Method | View | Description |
|-------|--------|------|-------------|
| `/projects/` | GET | ProjectListView | List all projects |
| `/projects/<uuid>/` | GET | ProjectDetailView | Project details page |
| `/projects/new/` | GET/POST | ProjectCreateView | Create new project |
| `/projects/<uuid>/edit/` | GET/POST | ProjectUpdateView | Edit project |
| `/projects/<uuid>/delete/` | POST | ProjectDeleteView | Delete project |

### Feature Management Routes

| Route | Method | View | Description |
|-------|--------|------|-------------|
| `/features/` | GET | FeatureListView | List all features |
| `/features/<uuid>/` | GET | FeatureDetailView | Feature details |
| `/features/new/` | GET/POST | FeatureCreateView | Create new feature |
| `/features/<uuid>/edit/` | GET/POST | FeatureUpdateView | Edit feature |
| `/features/<uuid>/delete/` | POST | FeatureDeleteView | Delete feature |

### Review Management Routes

| Route | Method | View | Description |
|-------|--------|------|-------------|
| `/reviews/` | GET | ReviewListView | List all reviews |
| `/reviews/<uuid>/` | GET | ReviewDetailView | Review details |
| `/reviews/new/` | GET/POST | ReviewCreateView | Create new review |
| `/reviews/<uuid>/edit/` | GET/POST | ReviewUpdateView | Edit review |
| `/reviews/<uuid>/delete/` | POST | ReviewDeleteView | Delete review |
| `/reviews/<uuid>/updatecontent/` | POST | review_content_update | Update review content via AJAX |

### Document Routes

| Route | Method | View | Description |
|-------|--------|------|-------------|
| `/reviews/<uuid>/documents/upload/` | POST | upload_document | Upload document to review |
| `/documents/<uuid>/delete/` | POST | delete_document | Delete document |
| `/documents/<uuid>/download/` | GET | download_document | Download document file |

### Reporting & Dashboard Routes

| Route | Method | View | Description |
|-------|--------|------|-------------|
| `/matrix/project/<uuid>/` | GET | review_matrix | Team × Phase review matrix |
| `/team/<uuid>/dashboard/` | GET | team_dashboard | Team-specific dashboard |

---

## System Components

### 1. Authentication & Authorization System

**Current Implementation**:
- Django built-in session authentication
- Login required via `@login_required` decorator and `LoginRequiredMixin`
- Permission checks at view level

**Future Enhancements** (Level 3):
- Microsoft Entra ID OAuth2 integration
- Role-based access control (RBAC)
- Object-level permissions (Django Guardian)
- Team-based data scoping

**User Roles**:
```python
USER_ROLE_CHOICES = [
    ('admin', 'System Administrator'),
    ('project_owner', 'Project Owner'),
    ('team_lead', 'Team Lead'),
    ('reviewer', 'Reviewer'),
    ('viewer', 'Viewer'),
]
```

### 2. Audit & Compliance System

**AuditLog Model**:
- Tracks all entity changes
- Immutable (append-only)
- Records: action, previous_value, new_value, performed_by, performed_at

**Supported Actions**:
- `created` - New entity created
- `updated` - Entity fields modified
- `deleted` - Entity deleted
- `status_changed` - Review status transition
- `approved` - Review approved
- `declined` - Review declined
- `reassigned` - Review reassigned to different user

**Auto-Triggering**:
- Signals automatically create AuditLog entries on save/delete
- No manual audit logging required

### 3. Review Status Lifecycle

**Status Flow**:
```
┌──────┐
│ OPEN │ ◄─────────────────┐
└───┬──┘                   │
    │                      │
    ▼                      │
┌────────────┐             │
│   STARTED  │             │
└────┬───────┘             │
     │                     │
     ▼                     │
┌──────────────┐           │
│ IN_PROGRESS  ┼──────────┤
│              │          │
│    ┌────────┴──────┐    │
│    │               │    │
│    ▼               ▼    │
│ ┌────────┐   ┌─────────┐│
│ │APPROVED│   │ DECLINED││
│ └────────┘   └────┬────┘│
│                   │     │
│                   └─────┘
│
└──► Terminal State
```

**Key Rules**:
- Only one review per (Feature, Team, SDLCPhase)
- Status changes trigger audit entries
- Timeline captured (started_at, completed_at, approved_at)
- Comments and result summary required for approval

### 4. Document Management System

**Storage Structure**:
```
media/
└── documents/
    └── {review_id}/
        ├── threat_model_a1b2c3d4.pdf
        ├── design_doc_e5f6g7h8.docx
        ├── test_report_i9j0k1l2.xlsx
        └── ...
```

**Features**:
- UUID-based organization
- File type classification (threat_model, design_doc, test_report, etc.)
- Version tracking
- Upload timestamp and user recording
- Soft delete (is_active flag)

### 5. Filtering & Search System

**API Filtering Backend**:
- `DjangoFilterBackend` for field-based filtering
- `SearchFilter` for text search across multiple fields
- `OrderingFilter` for sorting

**Example Search**:
```
GET /api/features/?search=authentication&status=draft&ordering=-created_at
```

### 6. Pagination System

**Configuration**:
- Default: 20 results per page
- Configurable via `PAGE_SIZE` in settings
- Includes: count, next, previous, results

**Response**:
```json
{
  "count": 150,
  "next": "http://localhost:8000/api/features/?page=2",
  "previous": null,
  "results": [...]
}
```

---

## User Flows

### Flow 1: Create and Complete a Review

```
1. LOGIN
   └─→ User accesses /login/
   └─→ Enters credentials
   └─→ Redirected to home dashboard

2. CREATE REVIEW
   └─→ Navigate to /reviews/new/
   └─→ Select Feature, Team, SDLC Phase
   └─→ Submit form
   └─→ Review created with status='open'
   └─→ Audit log entry created

3. START REVIEW
   └─→ Navigate to /reviews/<id>/
   └─→ Click "Start Review" button
   └─→ Status → 'started'
   └─→ started_at timestamp captured
   └─→ Audit log entry created

4. PERFORM REVIEW
   └─→ Fill in input_details (checklist/findings)
   └─→ Update /reviews/<id>/updatecontent/
   └─→ Status → 'in_progress'

5. UPLOAD DOCUMENTS
   └─→ POST /reviews/<id>/documents/upload/
   └─→ Upload threat_model, design_doc, etc.
   └─→ Documents stored with review reference

6. COMPLETE REVIEW
   └─→ Fill in result_summary
   └─→ Add comments
   └─→ PATCH /reviews/<id>/change_status/
   └─→ Status → 'approved'
   └─→ approved_at timestamp captured
   └─→ Audit log entry created

7. VERIFY COMPLETION
   └─→ GET /api/projects/{id}/ssdlc_status/
   └─→ View completion percentage for project
```

### Flow 2: Monitor Project Progress

```
1. PROJECT DASHBOARD
   └─→ User navigates to /projects/
   └─→ Views all projects

2. SELECT PROJECT
   └─→ Click on specific project
   └─→ GET /projects/<id>/details
   └─→ View all features in project

3. VIEW REVIEW MATRIX
   └─→ Click "Review Matrix"
   └─→ GET /features/<id>/review_matrix/
   └─→ Display Team × Phase grid
   └─→ See status for each combination

4. DRILL DOWN
   └─→ Click on specific review cell
   └─→ GET /reviews/<id>/
   └─→ View full review details
   └─→ See audit trail

5. TEAM DASHBOARD
   └─→ Get /team/<id>/dashboard/
   └─→ View all reviews assigned to team
   └─→ Filter by status
   └─→ Prioritize reviews
```

### Flow 3: Perform Compliance Audit

```
1. ACCESS AUDIT LOGS
   └─→ Navigate to Django Admin: /admin/
   └─→ Select "Audit Logs"

2. FILTER BY ENTITY
   └─→ Filter by entity_type (review, project, feature)
   └─→ Filter by action (updated, status_changed)

3. VIEW CHANGES
   └─→ See previous_value and new_value
   └─→ See performer and timestamp
   └─→ Verify approval chain

4. COMPLIANCE REPORT
   └─→ Export audit logs
   └─→ Generate timeline for each review
   └─→ Verify all approvals documented
```

---

## Security & Audit Trail

### Security Features

**1. Authentication**:
- Django session-based authentication
- CSRF protection
- Secure password hashing (PBKDF2)

**2. Authorization**:
- Permission-based access control
- `@login_required` on sensitive views
- Future: Object-level permissions (Django Guardian)

**3. Data Protection**:
- No sensitive data in logs
- All passwords hashed
- Media files stored securely

**4. Input Validation**:
- Model-level validators
- Serializer-level validation
- URL validation for external links

### Audit Trail Features

**Complete Audit Logging**:
- Every create/update/delete recorded
- User performing action tracked
- Timestamp of each action
- Before/after values stored
- IP address logged (when available)

**AuditLog Entry Example**:
```python
{
    "id": "uuid",
    "entity_type": "review",
    "entity_id": "review-uuid",
    "action": "status_changed",
    "previous_value": {"status": "in_progress"},
    "new_value": {"status": "approved"},
    "performed_by": user_object,
    "performed_at": "2026-01-25T14:30:00Z",
    "ip_address": "192.168.1.100"
}
```

**Historical Records** (SimpleHistory):
- Automatic version history for all models
- Access via `HistoricalReview`, `HistoricalFeature`, etc.
- Admin interface shows change history
- Useful for tracking configuration changes

**Compliance Reports**:
- Extract audit logs for specific date ranges
- Generate approval chains
- Verify review completion timelines
- Track policy violations

---

## API Response Formats

### Success Response (200 OK)

**Single Object**:
```json
{
  "id": "uuid",
  "name": "Feature Name",
  "status": "approved",
  "created_at": "2026-01-20T10:00:00Z"
}
```

**List Response**:
```json
{
  "count": 50,
  "next": "http://localhost:8000/api/reviews/?page=2",
  "previous": null,
  "results": [
    { "id": "uuid", "name": "Review 1", ... },
    { "id": "uuid", "name": "Review 2", ... }
  ]
}
```

### Creation Response (201 Created)

```json
{
  "id": "newly-created-uuid",
  "name": "New Review",
  "status": "open",
  "created_at": "2026-01-25T14:30:00Z"
}
```

### Error Response (4xx/5xx)

**Validation Error (400 Bad Request)**:
```json
{
  "field_name": ["Error message"],
  "another_field": ["Error 1", "Error 2"]
}
```

**Not Found (404)**:
```json
{
  "detail": "Not found."
}
```

**Unauthorized (401)**:
```json
{
  "detail": "Authentication credentials were not provided."
}
```

**Forbidden (403)**:
```json
{
  "detail": "You do not have permission to perform this action."
}
```

---

## Deployment Architecture

### Production Environment

```
┌─────────────────────────────────────────────────────────┐
│                    Client Browser                       │
└────────────────────┬──────────────────────────────────┘
                     │ HTTPS
                     ▼
        ┌──────────────────────────┐
        │    Nginx Reverse Proxy   │
        │  - SSL/TLS Termination   │
        │  - Load Balancing        │
        └──────────────┬───────────┘
                       │
        ┌──────────────▼───────────┐
        │  Django Application      │
        │  (Gunicorn/uWSGI)        │
        │  - Multiple Workers      │
        │  - Load Balanced         │
        │  - Stateless Design      │
        └──────────────┬───────────┘
                       │
        ┌──────────────▼───────────────────────┐
        │    PostgreSQL Database Cluster       │
        │  - Primary-Replica Setup             │
        │  - Automated Backups                 │
        │  - Connection Pooling                │
        └──────────────┬───────────────────────┘
                       │
        ┌──────────────▼───────────┐
        │  File Storage (S3/NFS)   │
        │  - Document Storage      │
        │  - Backup Archive        │
        └──────────────────────────┘
```

### CI/CD Pipeline

```
Developer Push to Git
         │
         ▼
    Run Tests
         │
         ▼
    Run Linting
         │
         ▼
    Build Docker Image
         │
         ▼
    Push to Registry
         │
         ▼
    Deploy to Staging
         │
         ▼
    Run Integration Tests
         │
         ▼
    Deploy to Production
         │
         ▼
    Health Checks
```

---

## Performance Optimization

### Database Optimization

**Indexes**:
```python
# Audit Log lookups
Index(['entity_type', 'entity_id'])
Index(['performed_by', 'performed_at'])

# Common filters
Index(['status', 'created_at'])
Index(['feature_id', 'team_id', 'sdlc_phase_id'])  # Unique together
```

**Query Optimization**:
- Use `select_related()` for foreign keys
- Use `prefetch_related()` for reverse relationships
- Pagination to limit result sets
- Filtering at database level, not application level

### Caching Strategy

**Django Cache Framework**:
- Cache team and phase listings (low-change data)
- Cache user profiles
- Cache SDLC phases (ordered list)

**Query Result Caching**:
- Cache project feature counts
- Cache review statistics
- TTL: 5-15 minutes for most caches

---

## Conclusion

This SSDLC Portal Level 1 provides:

✅ **Complete Data Model** - 8 well-designed models with relationships  
✅ **RESTful API** - Comprehensive endpoints with filtering/search  
✅ **Web UI** - Django templates for CRUD operations  
✅ **Audit Trail** - Complete compliance tracking  
✅ **Security** - Authentication, authorization, input validation  
✅ **Documentation** - This comprehensive architecture guide  

**Next Steps**:
- Level 2: Enhanced UI with dashboards
- Level 3: Microsoft Entra ID integration with RBAC
- Level 4: Advanced reporting and notifications

---

*Document Generated: February 2026*  
*Project Status: Level 1 Complete*  
*Architecture Version: 1.0*
