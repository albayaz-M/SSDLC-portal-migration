# SSDLC Governance Portal – Architecture & Feature Specification

## 0. Document Overview

**Owner:** Security / AppSec Team  
**Purpose:** Define the architecture and key features for a web application that allows security-related teams (AppSec, Network, VAPT, etc.) to complete the SSDLC process per feature/product and provide formal confirmation/approval.

This portal is intended to be used **across many products** in the organization, where each **feature** can be at a different **SDLC phase** and involve multiple **teams**.

---

## 1. Goals & Non-Goals

### 1.1 Goals

- Centralize SSDLC governance for:
  - Multiple **products/projects**
  - Multiple **features per product**
  - Multiple **teams per feature** (AppSec, Network, VAPT, …)
- Standardize SDLC phases:
  - Requirement, Design, Development, Testing, Deployment, Maintenance
- Track and audit:
  - **Which team** did **what review** for **which feature** at **which SDLC phase**
  - Statuses: Open, Started, In Progress, Approved, Declined
  - Comments, documents, timelines
- Integrate with corporate identity:
  - **Login with Microsoft credentials** (Microsoft Entra ID / Azure AD / corporate IdP).
- Provide CRUD interfaces for:
  - SDLC phases
  - Teams
  - Projects
  - Features
  - Users

### 1.2 Non-Goals (Initial Phase)

- Deep integration with CI/CD pipelines (can be future enhancement).
- Automated scanning/orchestration (e.g., kicking off SAST/DAST tools).
- Replacing ticketing systems (JIRA, Azure DevOps); instead we can reference them.

---

## 2. Actors & Roles

### 2.1 Teams Involved

- **AppSec Team**
- **Network Team**
- **VAPT Team**
- Additional teams as needed (e.g., Infra, Privacy, Compliance).

### 2.2 User Roles

> These roles are logical and can be mapped to Microsoft groups or application roles.

| Role               | Description                                                                 |
|--------------------|-----------------------------------------------------------------------------|
| **System Admin**   | Manages users, teams, SDLC phases, global configuration.                    |
| **Project Owner**  | Creates and manages projects and features; initiates SSDLC workflows.       |
| **Team Lead**      | Manages team members; assigns reviews; approves or declines at team level. |
| **Reviewer**       | Member of a team (AppSec, Network, VAPT); fills in SSDLC details.          |
| **Read-only User** | Can view project/feature status and reports but cannot modify.             |

---

## 3. High-Level Functional Requirements

### 3.1 Authentication & Authorization

- **Login with Microsoft / corporate credentials** using OpenID Connect/OAuth2.
- Role-based access control (RBAC) based on:
  - User role (Admin, Project Owner, etc.)
  - Team membership
- Support Single Sign-On (SSO).

### 3.2 Home Page

After login, the **Home** page provides:

- **Create SDLC Phase** (Admin-only or appropriate role)
- **Create Teams**
- **Create Projects**
- **Existing Products/Projects**
  - View list of projects
  - Drill down into features and SSDLC status

From **Existing Products/Projects**:

- **Create Feature**
- **Select Existing Feature**
  - **Select Team**
    - **Select SDLC Phase**
      - **Input Details**
      - **Result**
      - **Status**
      - **Comments**
      - **Status values:** Open, Started, In Progress, Approved, Declined
      - **Document details**
      - **Timeline (date/time)**

### 3.3 Side Navigation (Global)

- **Manage SDLC (CRUD)**
  - Add/remove/update SDLC phases
  - Default phases:
    1. Requirement
    2. Design
    3. Development
    4. Testing
    5. Deployment
    6. Maintenance
- **Manage Teams (CRUD)**
- **Manage Projects (CRUD)**
  - Within a project: **Manage Features (CRUD)**
- **Manage Users** (Admin only)
  - Assign roles and team memberships

### 3.4 Projects

Each project (product) has:

1. **Project Name** *(required)*
2. **Product Type** *(required)*
   - Example values: SaaS, Component, Library, On-Prem, Mobile App, etc.
3. **Description**
4. **URLs**
   - Could be comma-separated or a separate list (e.g., prod URL, staging URL, API endpoints)

### 3.5 Features

Each feature under a project has:

1. **Feature Name** *(required)*
2. **Feature Description**
3. **Status** (e.g., Draft, In Review, Released, Deprecated)
4. **Timeline**
   - Start date, target release date, or created/updated timestamps
5. **Documents**
   - Links or uploads (e.g., design docs, threat models, test reports)

### 3.6 Users

1. **Name** *(required)*
2. **Email** *(required)*
3. **Role** (Admin, Project Owner, Team Lead, Reviewer, Read-only)

User identity comes from Microsoft login (Name & Email), but application roles are managed within the portal.

### 3.7 Teams

1. **Team Name** *(required)*
2. **Team Description** *(required)*
3. **Team Strength**
   - Number of members or a short text/number
4. **Role Description**
   - What kind of reviews this team performs (e.g., AppSec: threat modeling, code review)

---

## 4. System Architecture

### 4.1 Architecture Style

- **Web-based**, multi-tenant (organization-wide)
- **3-tier architecture**:
  - Presentation (Web UI)
  - Application/Service layer (API + business logic)
  - Data layer (Relational DB + storage for documents)

### 4.2 Suggested Technology Stack (Example)

> Can be adapted to your organization’s standards.

- **Frontend:**  
  - SPA using React / Angular / Vue
  - TypeScript
- **Backend API:**  
  - .NET 8 / Java Spring Boot / Node.js (Express/NestJS)
- **Authentication:**  
  - Microsoft Entra ID / Azure AD; OpenID Connect + OAuth2
- **Database:**  
  - PostgreSQL / SQL Server / Azure SQL
- **File Storage:**  
  - Azure Blob Storage / S3 / File share for documents
- **Hosting:**  
  - Azure App Service / Kubernetes / On-prem Web Server

### 4.3 Context Diagram (Mermaid)

```mermaid
graph LR
    User[User (AppSec, Network, VAPT, PM, Admin)] --> Browser[Web Browser]

    Browser -->|OIDC/OAuth2| Auth[Microsoft Identity Provider]
    Browser --> API[SSDLC Portal API]

    API --> DB[(SSDLC Database)]
    API --> Storage[(Document Storage)]

    API --> Email[Notification/Email Service]

    subgraph Org Network
        API
        DB
        Storage
        Email
    end


5. Domain Model
5.1 Core Entities & Fields
5.1.1 User

id (UUID/PK)
name (required)
email (required, unique)
role (enum): Admin, ProjectOwner, TeamLead, Reviewer, Viewer
team_id (FK → Team, nullable)
is_active (bool)
created_at, updated_at

5.1.2 Team

id (UUID/PK)
name (required)
description (required)
strength (integer or short text)
role_description
created_at, updated_at

5.1.3 Project

id (UUID/PK)
name (required)
product_type (required) (enum/string)
description
urls (JSON/text array)
owner_user_id (FK → User) – optional
created_at, updated_at

5.1.4 Feature

id (UUID/PK)
project_id (FK → Project)
name (required)
description
status (enum: Draft, InReview, Released, Deprecated etc.)
planned_start_date (optional)
planned_release_date (optional)
created_at, updated_at

5.1.5 SDLCPhase

id (UUID/PK)
name (required) (e.g., Requirement, Design, Development, Testing, Deployment, Maintenance)
order_index (int – ordering of phases)
description
is_active (bool)
created_at, updated_at

5.1.6 Review / SSDLCRecord (Team x Feature x Phase)

This is the core entity that captures the status for each team at each SDLC phase for a given feature.


id (UUID/PK)
feature_id (FK → Feature)
team_id (FK → Team)
sdlc_phase_id (FK → SDLCPhase)
input_details (text/JSON)
result_summary (text)
status (enum):

Open
Started
InProgress
Approved
Declined


comments (text)
document_metadata (JSON / link to documents table)
created_by_user_id (FK → User)
assigned_to_user_id (FK → User, optional)
created_at, updated_at
started_at (datetime)
completed_at (datetime)
approved_at (datetime, if status = Approved)

5.1.7 Document

id (UUID/PK)
feature_id (FK → Feature) or review_id (FK → Review) — choose one or allow both
document_type (e.g., Threat Model, Design Doc, Test Report)
file_name
file_url / storage_key
uploaded_by_user_id (FK → User)
uploaded_at (datetime)
version (optional)

5.1.8 AuditLog

id (UUID/PK)
entity_type (User, Team, Project, Feature, Review, SDLCPhase, Document)
entity_id
action (Created, Updated, Deleted, StatusChanged, etc.)
previous_value (JSON)
new_value (JSON)
performed_by_user_id
performed_at (datetime)

5.2 Entity Relationship Diagram (Mermaid)
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c {font-family:"trebuchet ms", verdana, arial, sans-seriffont-size:16px;fill:rgb(204, 204, 204);}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edge-animation-slow {stroke-dashoffset:900animation-duration:50s;animation-timing-function:linear;animation-delay:0s;animation-iteration-count:infinite;animation-direction:normal;animation-fill-mode:none;animation-play-state:running;animation-name:dash;animation-timeline:auto;animation-range-start:normal;animation-range-end:normal;stroke-linecap:round;stroke-dasharray:9, 5;}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edge-animation-fast {stroke-dashoffset:900animation-duration:20s;animation-timing-function:linear;animation-delay:0s;animation-iteration-count:infinite;animation-direction:normal;animation-fill-mode:none;animation-play-state:running;animation-name:dash;animation-timeline:auto;animation-range-start:normal;animation-range-end:normal;stroke-linecap:round;stroke-dasharray:9, 5;}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .error-icon {fill:rgb(164, 65, 65)}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .error-text {fill:rgb(221, 221, 221)stroke:rgb(221, 221, 221);}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edge-thickness-normal {stroke-width:1px}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edge-thickness-thick {stroke-width:3.5px}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edge-pattern-solid {stroke-dasharray:0}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edge-thickness-invisible {stroke-width:0fill:none;}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edge-pattern-dashed {stroke-dasharray:3}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edge-pattern-dotted {stroke-dasharray:2}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .marker {fill:lightgreystroke:lightgrey;}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .marker.cross {stroke:lightgrey}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c svg {font-family:"trebuchet ms", verdana, arial, sans-seriffont-size:16px;}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c p {margin-top:0pxmargin-right:0px;margin-bottom:0px;margin-left:0px;}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .entityBox {fill:rgb(31, 32, 32)stroke:rgb(204, 204, 204);}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .relationshipLabelBox {fill:rgb(32, 31, 31)opacity:0.7;background-color:rgb(32, 31, 31);}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .relationshipLabelBox rect {opacity:0.5}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .labelBkg {background-color:rgba(32, 31, 31, 0.5)}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edgeLabel .label {fill:rgb(204, 204, 204)font-size:14px;}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .label {font-family:"trebuchet ms", verdana, arial, sans-serifcolor:rgb(204, 204, 204);}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edge-pattern-dashed {stroke-dasharray:8, 8}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .node rect, #mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .node circle, #mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .node ellipse, #mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .node polygon {fill:rgb(31, 32, 32)stroke:rgb(204, 204, 204);stroke-width:1px;}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .relationshipLine {stroke:lightgreystroke-width:1;fill:none;}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .marker {stroke-width:1fill:none;stroke:lightgrey;}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c :root {--mermaid-font-family:"trebuchet ms",verdana,arial,sans-serif}
#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c{font-family:"trebuchet ms",verdana,arial,sans-serif;font-size:16px;fill:#ccc;}@keyframes edge-animation-frame{from{stroke-dashoffset:0;}}@keyframes dash{to{stroke-dashoffset:0;}}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edge-animation-slow{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 50s linear infinite;stroke-linecap:round;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edge-animation-fast{stroke-dasharray:9,5!important;stroke-dashoffset:900;animation:dash 20s linear infinite;stroke-linecap:round;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .error-icon{fill:#a44141;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .error-text{fill:#ddd;stroke:#ddd;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edge-thickness-normal{stroke-width:1px;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edge-thickness-thick{stroke-width:3.5px;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edge-pattern-solid{stroke-dasharray:0;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edge-thickness-invisible{stroke-width:0;fill:none;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edge-pattern-dashed{stroke-dasharray:3;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edge-pattern-dotted{stroke-dasharray:2;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .marker{fill:lightgrey;stroke:lightgrey;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .marker.cross{stroke:lightgrey;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c svg{font-family:"trebuchet ms",verdana,arial,sans-serif;font-size:16px;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c p{margin:0;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .entityBox{fill:#1f2020;stroke:#ccc;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .relationshipLabelBox{fill:hsl(20, 1.5873015873%, 12.3529411765%);opacity:0.7;background-color:hsl(20, 1.5873015873%, 12.3529411765%);}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .relationshipLabelBox rect{opacity:0.5;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .labelBkg{background-color:rgba(32.0000000001, 31.3333333334, 31.0000000001, 0.5);}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edgeLabel .label{fill:#ccc;font-size:14px;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .label{font-family:"trebuchet ms",verdana,arial,sans-serif;color:#ccc;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .edge-pattern-dashed{stroke-dasharray:8,8;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .node rect,#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .node circle,#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .node ellipse,#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .node polygon{fill:#1f2020;stroke:#ccc;stroke-width:1px;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .relationshipLine{stroke:lightgrey;stroke-width:1;fill:none;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c .marker{fill:none!important;stroke:lightgrey!important;stroke-width:1;}#mermaid-2a2ea629-9797-46dc-922b-20cacb57525c :root{--mermaid-font-family:"trebuchet ms",verdana,arial,sans-serif;}ownscreates/assigneduploadsbelongs toperformshas membershashashasapplies tomay link toUSERPROJECTREVIEWDOCUMENTTEAMFEATURESDLCPhase

6. Key User Flows
6.1 Login Flow

User navigates to the SSDLC Portal URL.
Application redirects to Microsoft login (OIDC).
User authenticates with corporate credentials.
On successful login:

Check if user exists in User table.
If not, optionally auto-provision with default role (e.g., Viewer) or deny until Admin assigns a role.


Redirect to Home Page with appropriate permissions.

6.2 Admin: Manage SDLC Phases

Admin opens Manage SDLC from side tab.
Admin can:

Create new phase with name, description, order_index, is_active.
Update existing phase (rename, re-order).
Deactivate a phase (soft delete).


These phases populate the Select SDLC phase dropdown in the feature workflow.

6.3 Admin: Manage Teams

Admin navigates to Manage Team.
Create team with:

Team name, description, strength, role description.


Optionally assign users to teams.
Teams become available when selecting Team in the feature workflow.

6.4 Admin/Project Owner: Manage Projects and Features
Create Project

Go to Manage Project.
Click Create Project.
Enter:

Project name (required)
Product type (required)
Description
URLs


Save project.

Create Feature

Open a specific project.
Go to Manage Features or use Create Feature.
Enter:

Feature name (required)
Description
Initial status (e.g., Draft)
Timeline (optional)
Attach initial documents (optional)


Save feature.

6.5 Reviewer Flow: SSDLC Review for a Feature
From Home → Existing Products → Select Project → Select Feature:

Select Feature

View current feature details and overall SSDLC status.


Select Team

Choose from AppSec / Network / VAPT / other configured teams.


Select SDLC Phase

Requirement / Design / Development / Testing / Deployment / Maintenance.


Input Details

input_details fields (customizable per team/phase or a generic form), e.g.:

Risk assessment
Threat modeling summary
Control checklist




Result

result_summary capturing decisions & findings.


Status

Update status through a lifecycle:

Open → Started → InProgress → Approved / Declined




Comments

Add free-form comments for context and discussion.


Documents

Upload or link relevant docs (PDF, DOCX, links to Confluence, etc.).


Timeline

Automatically capture created_at, started_at, completed_at, approved_at.


Save / Submit

On save, create or update a Review record.
Notify relevant stakeholders (email/notification, future enhancement).




7. Status Lifecycle
7.1 Review Status Transition
Allowed transitions:

Open → Started
Started → InProgress
InProgress → Approved
InProgress → Declined
Declined → InProgress (rework)
Approved → (Read-only; only Admin can revert if needed)

Validation:

Only members of the assigned Team or higher-privileged roles (ProjectOwner, Admin) may change status.
Approved should require:

Mandatory fields completed (e.g., result_summary).
At least one document or explicit checkbox that no document is required.




8. Security & Compliance Considerations
Given your focus on application security and broken access control, this part is critical.
8.1 Authentication

Use OpenID Connect with Microsoft Entra ID / Azure AD.
Validate ID tokens and access tokens server-side.
Use HTTPS for all endpoints.

8.2 Authorization

Enforce RBAC at the API layer:

Every API checks:

User role
Team membership
Project/Feature access (only authorized users can see certain projects if needed).




Protect against Broken Access Control:

Never rely solely on front-end checks.
Validate feature_id, project_id, review_id ownership on the server side.
Implement scoped queries (e.g., a Reviewer in Team A cannot modify Team B’s reviews).



8.3 Data Protection

Encrypt data at rest (database & storage).
Encrypt all network traffic (TLS).
Limit PII storage (Name, Email only; no passwords stored locally).

8.4 Auditing

Log all critical actions into AuditLog.
Make logs immutable (append-only, write-once).
Provide an admin UI or export capability for audits (security reviews, compliance).


9. API Design (High-Level)

Here is a high-level (REST style) interface. Adjust paths/names to your standards.

9.1 Auth

GET /api/me – Get current user profile & roles (after authentication).

9.2 Users

GET /api/users
POST /api/users
PUT /api/users/{id}
DELETE /api/users/{id} (soft delete)

9.3 Teams

GET /api/teams
POST /api/teams
PUT /api/teams/{id}
DELETE /api/teams/{id}

9.4 SDLC Phases

GET /api/sdlc-phases
POST /api/sdlc-phases
PUT /api/sdlc-phases/{id}
DELETE /api/sdlc-phases/{id}

9.5 Projects

GET /api/projects
POST /api/projects
GET /api/projects/{id}
PUT /api/projects/{id}
DELETE /api/projects/{id}

9.6 Features

GET /api/projects/{projectId}/features
POST /api/projects/{projectId}/features
GET /api/features/{id}
PUT /api/features/{id}
DELETE /api/features/{id}

9.7 Reviews (SSDLC Records)

GET /api/features/{featureId}/reviews
POST /api/features/{featureId}/reviews
GET /api/reviews/{id}
PUT /api/reviews/{id}
PATCH /api/reviews/{id}/status (update status only)

9.8 Documents

POST /api/features/{featureId}/documents or /api/reviews/{reviewId}/documents
GET /api/features/{featureId}/documents
GET /api/documents/{id}
DELETE /api/documents/{id}


10. UI Structure (Feature Spec)
10.1 Home Page

Top bar:

User info, logout


Main actions:

Create SDLC Phase
Create Teams
Create Projects


Section: Existing Projects

Table:

Name
Product Type
Number of Features
Overall SSDLC Health (e.g., % of approved reviews)





10.2 Side Navigation

Home
Manage SDLC
Manage Teams
Manage Projects

When clicking a project: Manage Features


Manage Users (Admin only)

10.3 Project Detail Page

Project summary (name, type, description, URLs).
List of features:

Name
Status

of pending reviews


of approved reviews



Actions: Create Feature, Edit Project

10.4 Feature Detail Page
Sections:

Feature Summary

Name, description, status, timeline.


Documents

List with upload/add buttons.


SSDLC Reviews Matrix

Table (Team vs SDLC Phase) with status:



Team \ PhaseRequirementDesignDevelopmentTestingDeploymentMaintenanceAppSecApprovedOpen----Network-InProgress----VAPT---Open--

Clicking a cell opens the Review Form for that Team + Phase.


Review Form Modal/Page

Team, SDLC Phase (read-only).
Input details (rich text/structured form).
Result summary.
Status dropdown.
Comments.
Document uploads.
Timeline info (read-only).




11. Reporting & Future Enhancements
11.1 Reports

Feature-level SSDLC completeness:

For each feature, show completion % of all team-phase combinations.


Team workload dashboard:

Reviews assigned, due, and overdue.


Audit/export:

CSV/Excel export of reviews for compliance audits.



11.2 Possible Future Enhancements

Integrate with:

JIRA/Azure DevOps for linking tickets.
CI/CD tools to auto-create or update reviews.


Configurable checklists per phase & team.
Custom SDLC workflows per product type.
Notification engine (emails, Teams notifications).


12. Summary
This SSDLC Governance Portal will:

Provide a central, auditable system for security and infra teams to track SSDLC activities.
Support multiple products, features, teams, and phases.
Integrate with Microsoft identity for secure login.
Reduce broken access control risk through robust, server-side RBAC and auditing.