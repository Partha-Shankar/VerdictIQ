# Change Log: 2026-09-28 — Local Test Accounts & Auth Endpoint Alignment

**Date**: September 28, 2026  
**Author / Team Lead**: Partha Shankar  
**Project**: VerdictIQ (College Major Project / Capstone Engineering System)  
**Scope**: Authentication Subsystem (`backend/app/api/v1/endpoints/auth.py`, `src/pages/login.astro`, `src/pages/register.astro`, `backend/verdictiq.db`)

---

## 1. Context & Objective
The user requested login credentials for local testing with 2 active accounts. 

To provide immediate, frictionless evaluation:
1. Two fully populated and active test accounts were provisioned in the live SQLite database (`verdictiq.db`) using the backend registration and password hashing pipeline.
2. Verified both accounts authenticate with HTTP 200 and produce valid RS/HS256 JWT bearer tokens with complete user profile schemas.
3. Added a quick "Demo / Local Testing Credentials" helper box with an "Autofill Demo" button to [`src/pages/login.astro`](file:///c:/Users/ParthaShankar/Projects/LawAssist-clone/src/pages/login.astro).
4. Corrected endpoint URL routing from legacy `/api/v1/auth/*` to canonical `/api/auth/*` and aligned request body schema keys (`rememberMe`, `firstName`, `lastName`, `organization`, `practiceArea`).

---

## 2. Test Account Credentials

| Account Role | Email Address | Password | Organization | Practice Area | Plan |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Primary Account** | `advocate@verdictiq.com` | `Password123!` | VerdictIQ Chambers | Litigation | Full Suite (`FREE`) |
| **Secondary Account** | `demo@verdictiq.com` | `Password123!` | Apex Legal Chambers | Corporate | Full Suite (`FREE`) |

---

## 3. Verification & API Confirmation
Both accounts were tested via direct API invocation against the running FastAPI backend (`http://127.0.0.1:8002`):
- `POST /api/auth/login` with `advocate@verdictiq.com` -> `HTTP 200 OK` (User: Partha Shankar, access token issued).
- `POST /api/auth/login` with `demo@verdictiq.com` -> `HTTP 200 OK` (User: Demo Advocate, access token issued).
- Verified Astro production build (`npm run build`) completed with 0 errors.
