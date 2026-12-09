# Login and Signup Architecture

This document describes the architecture for the Login and Signup flows in the SSDLC Portal project.

## Overview
The authentication system consists of two main flows:
- **Login**: Allows existing users to authenticate and access the portal.
- **Signup**: Allows new users to register and create an account.

Both flows interact with the frontend, backend, and database, and may include email verification for signup.

## Architecture Diagram (Mermaid)

```mermaid
flowchart TD
    A[User] -->|Open Login/Signup Page| B[Frontend (HTML/JS)]
    B -->|Submit Login Form| C[Backend (Django Views)]
    B -->|Submit Signup Form| D[Backend (Django Views)]
    C -->|Validate Credentials| E[(Database)]
    D -->|Validate & Create User| E
    D -->|Send Verification Email| F[Email Service]
    F -->|User Clicks Verification Link| G[Backend (Verify Email)]
    G -->|Activate Account| E
    C -->|Return Auth Token/Session| H[Frontend]
    D -->|Return Signup Success| H
    H -->|Access Portal| I[Protected Resources]
```

## Flow Descriptions

### Login Flow
1. User opens the login page: `/login/` (UI)
2. User submits credentials via the frontend (POST `/login/`)
3. Backend validates credentials using Django's authentication system.
4. If valid, backend creates a session and redirects to the dashboard (`/`).
5. User can access protected resources (requires authentication/session).

#### API Endpoints (Login)
- **UI:**
    - `GET /login/` — Render login form
    - `POST /login/` — Submit login credentials
- **Logout:**
    - `GET /logout/` — Log out user and redirect to login
- **API (if using token-based auth):**
    - `/api/auth/login/` (not present by default, add if needed)
    - `/api/auth/me/` — Get current authenticated user (see: `/core/auth/me/`)

### Signup Flow
*Note: Signup/registration endpoint is not present in the current UI routes. If registration is required, it should be implemented as:*
- `GET /signup/` — Render signup form
- `POST /signup/` — Submit registration details

#### Typical Signup Flow (to implement):
1. User opens the signup page: `/signup/` (UI)
2. User submits registration details (POST `/signup/`)
3. Backend validates and creates a new user in the database.
4. Backend sends a verification email (if enabled).
5. User clicks the verification link (e.g., `/verify-email/<token>/`), backend activates the account.
6. User can now log in and access protected resources.

#### API Endpoints (Signup/Registration)
- **UI:**
    - `/signup/` (to be implemented)
- **API:**
    - `/api/users/` — List users (GET), not for registration
    - `/api/auth/me/` — Get current user
    - *No direct registration endpoint found; add `/api/auth/register/` if needed*

#### Email Verification (if implemented)
- `/verify-email/<token>/` (to be implemented)

---
## Endpoint Summary Table

| Flow   | Endpoint (UI)         | Method | Purpose                                 |
|--------|-----------------------|--------|-----------------------------------------|
| Login  | `/login/`             | GET    | Render login form                       |
| Login  | `/login/`             | POST   | Submit credentials                      |
| Logout | `/logout/`            | GET    | Log out user                            |
| Signup | `/signup/`            | GET    | Render signup form (to implement)       |
| Signup | `/signup/`            | POST   | Submit registration (to implement)      |
| Verify | `/verify-email/<token>/` | GET | Email verification (to implement)       |
| API    | `/api/auth/me/`       | GET    | Get current authenticated user          |
| API    | `/api/users/`         | GET    | List users (admin only)                 |

---
This architecture ensures secure and robust authentication for the SSDLC Portal. Endpoints for signup and email verification should be added as needed.