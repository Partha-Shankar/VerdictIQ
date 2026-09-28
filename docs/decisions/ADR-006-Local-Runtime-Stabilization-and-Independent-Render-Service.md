# ADR-006: Independent Cloud Backend, Deployment Bridge, and Runtime Resilience

* **Status**: Accepted
* **Date**: 2026-09-28
* **Author / Team Lead**: Partha Shankar

---

## 1. Context

During the transition from the legacy prototype to the **VerdictIQ** capstone engineering project, several operational and runtime constraints arose:
1. **Preservation Constraint**: The user required that the existing production backend (`lawassist-backend`, service `srv-d9qniuvavr4c73fv4jl0`) remain completely intact and functional, with an entirely distinct backend service created for VerdictIQ.
2. **GitHub App Permission Scope**: Render was authorized to access `Partha-Shankar/LawAssist`, but not the newly created private repository `Partha-Shankar/VerdictIQ`.
3. **Python Runtime Dependencies**: SQLAlchemy 2.0 Asyncio required `greenlet` in Render's Linux runtime environment. Additionally, when running without an external PostgreSQL instance (such as on Render's Free tier or during local test execution), the async engine required `aiosqlite`.
4. **Starlette 0.40+ State Handling**: The `slowapi` rate-limiting middleware threw `AttributeError: 'State' object has no attribute 'view_rate_limit'` on endpoints without explicit rate-limit decorators because modern Starlette raises on uninitialized state attributes. Furthermore, without a reachable Redis instance on the Free tier, SlowAPI failed with connection errors.
5. **Local Port Collision**: Port 8000 on the local development workstation was occupied by a pre-existing Docker service (`tia-production-reference-api-1`).

---

## 2. Decisions

1. **Independent Render Service**:
   - Provisioned **`verdictiq-backend`** (`srv-dat3dj942hec73fb8ub0`, URL: `https://verdictiq-backend-s5xo.onrender.com`) on Render's Free tier.
   - Maintained `lawassist-backend` completely untouched on branch `main`.
2. **Deployment Bridge Strategy**:
   - Pushed stable releases to `https://github.com/Partha-Shankar/VerdictIQ.git` on branch `main` as the canonical source repository.
   - Pushed simultaneous builds to branch `verdictiq` on `https://github.com/Partha-Shankar/LawAssist.git`, allowing Render's existing GitHub app connection to deploy the new service cleanly without repo permission errors or interference with the original project.
3. **Database Driver Resiliency**:
   - Added `greenlet>=3.1.1` and `aiosqlite>=0.20.0` to all dependency manifests (`requirements.txt`, `backend/requirements.txt`, `backend/pyproject.toml`).
   - Enabled automatic fallback to SQLite when `DATABASE_URL` is omitted.
4. **Rate Limiter & Middleware Hardening**:
   - Added `init_request_state` middleware in `backend/app/main.py` ensuring `request.state.view_rate_limit = None` on every incoming request.
   - Configured `limiter` with `swallow_errors=True` and dynamic `_storage_uri` that falls back to in-memory rate limiting (`memory://`) when Redis is unreachable or unconfigured.
5. **Local Port & Reverse Proxy Mapping**:
   - Configured VerdictIQ's local backend to bind to `http://127.0.0.1:8002`.
   - Updated `app/vite.config.ts` to dynamically proxy `/api` requests to `process.env.VITE_BACKEND_URL || 'http://127.0.0.1:8002'`.

---

## 3. Consequences

- **Zero Downtime / Zero Interference**: `lawassist-backend` remained 100% unaffected while `verdictiq-backend` is successfully live in production.
- **Robustness**: The backend gracefully tolerates absent database strings (falling back to SQLite) and absent Redis servers (falling back to in-memory rate limiting).
- **Smooth Local Development**: Developers can run both Docker containers and the local VerdictIQ stack simultaneously without port conflicts.
