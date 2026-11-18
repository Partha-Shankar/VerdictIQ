# Change Log: 2026-09-29 — Environment Variable Normalization, Celery Offline Resilience & System Verification

**Date**: September 29, 2026  
**Author / Team Lead**: Partha Shankar  
**Project**: VerdictIQ (College Major Project / Capstone Engineering System)  
**Scope**: Environment Config (`backend/app/core/config.py`, `backend/.env`, `app/.env`), Celery Worker Resilience (`backend/app/workers/celery_app.py`, `backend/app/workers/tasks.py`, `backend/app/api/v1/endpoints/research.py`), Full System Verification.

---

## 1. Context & Objectives
The user provided production/local secrets (JWT Secret, Indian Kanoon API Key, Clerk credentials, and Groq API key from a screenshot) and requested:
1. End-to-end verification that all services, tests, and build artifacts function properly.
2. A definitive configuration guide for `.env` files across both the backend (`backend/.env`) and frontend web application (`app/.env`).
3. Proposal of 10 high-value academic and engineering features for the VerdictIQ capstone project, from which 4 will be selected for implementation.

---

## 2. Modifications Performed

### A. Environment Configuration & Aliasing
- **`backend/app/core/config.py`**:
  - Added `AliasChoices` for `jwt_secret_key` supporting both `JWT_SECRET_KEY` and `JWT_SECRET`.
  - Added `AliasChoices` for `cors_origins_raw` supporting `CORS_ORIGINS`, `CORS_ORIGIN`, `cors_origins`, and `cors_origin`.
- **`backend/.env`**:
  - Injected `GROQ_API_KEY=<REDACTED — key revoked>` from user screenshot.
  - Aligned `APP_ENV=development` for local cookie and CORS compatibility.
- **`app/.env`**:
  - Created `app/.env` configuring `VITE_API_BASE_URL=/api` and `VITE_BACKEND_URL=http://127.0.0.1:8002` for seamless Vite dev proxying.

### B. Celery Broker Offline Resilience
- **Issue**: When Celery background worker tasks were dispatched without an active local Redis broker, Kombu retried connections up to 20 times with exponential backoff, causing the research endpoints to hang for over 90 seconds.
- **Fix**:
  - Added `is_broker_reachable(timeout_seconds=0.2)` helper in `backend/app/workers/celery_app.py`.
  - Configured Celery settings: `broker_connection_retry_on_startup=False`, `broker_connection_max_retries=1`, `broker_connection_timeout=1.0`, and socket timeouts.
  - Wrapped task enqueueing in `backend/app/api/v1/endpoints/research.py` with `if is_broker_reachable():` and `apply_async(args=[session.id], retry=False)`.
  - Added socket connection timeouts to `run_async_pipeline` Redis event publisher in `backend/app/workers/tasks.py`.

---

## 3. Verification & Test Confirmation
1. **Pytest Test Suite**:
   - `.\.venv\Scripts\python.exe -m pytest -v`: **37 / 37 passed** (100% pass rate in 16.75s).
   - Verified unit tests for AI providers, Celery, Kanoon service, Redis caching, security tokens, and storage.
   - Verified integration tests for auth flow, research sessions, and user profiles.
2. **Astro Marketing/Portal Build**:
   - `node ./node_modules/astro/bin/astro.mjs build`: **24 static pages generated cleanly in 777ms**.
3. **Vite React Web App Build**:
   - `node ./node_modules/vite/bin/vite.js build`: **Built cleanly in 15.05s with 0 errors**.
4. **Live API Server Verification**:
   - Running FastAPI backend on port 8002:
   - `GET /health` -> `HTTP 200 OK` (`{"status":"degraded","components":{"database":"ok","redis":"unreachable"}}`).
   - `POST /api/auth/login` with `advocate@verdictiq.com` -> `HTTP 200 OK` (User: Partha Shankar, JWT token issued).
