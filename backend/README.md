# VerdictIQ — Backend REST API & Reasoning Engine (`backend/`)

> **FastAPI Backend Service**  
> **Runtime**: Python 3.12+ (SQLAlchemy 2.0 Asyncio, Greenlet, Pydantic v2, SlowAPI)  
> **Deployment Target**: Render Web Service (`https://verdictiq-backend-s5xo.onrender.com`)

---

## 1. Overview

The `backend/` directory implements the REST API and inference integration for **VerdictIQ**. It exposes endpoints for:
- User registration, JWT access token authentication, and rotating HTTP-only session cookies
- Multi-stage legal research sessions: factual parsing, issue identification, Kanoon precedent retrieval, and Groq LLM synthesis
- User session history, bookmarks, analytical aggregates, and case citations
- Graceful database fallbacks (PostgreSQL for production; in-memory SQLite / `aiosqlite` for local dev and automated tests)
- Safe in-memory rate limiting (`slowapi` with `swallow_errors=True` fallback)

---

## 2. Directory Layout

```text
backend/
├── app/
│   ├── api/v1/          # Endpoints (auth, research, bookmarks, dashboard, analytics)
│   ├── core/            # Configuration (Pydantic Settings), logging, security & JWT
│   ├── db/              # SQLAlchemy AsyncSession lifecycle & Base metadata
│   ├── middleware/      # RequestID tracing and rate limit state initialization
│   ├── models/          # ORM models (User, ResearchSession, Judgment, Bookmark)
│   ├── schemas/         # Pydantic request/response validation schemas
│   ├── services/        # Business logic (UserService, GroqProvider, KanoonService)
│   └── workers/         # Celery task definitions
├── tests/
│   ├── conftest.py      # Isolated test SQLite engine & HTTPX AsyncClient fixtures
│   ├── integration/     # Integration test suite (auth, research, bookmarks)
│   └── unit/            # Unit tests (security, storage, parsers)
├── requirements.txt     # Production dependencies (including greenlet and aiosqlite)
├── pyproject.toml       # Build configuration, ruff linting & pytest settings
└── render.yaml          # Render Blueprint service declaration
```

---

## 3. Local Execution

```powershell
cd backend
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8002
```

- **Root API**: [http://127.0.0.1:8002/](http://127.0.0.1:8002/)
- **Swagger Documentation**: [http://127.0.0.1:8002/api/docs](http://127.0.0.1:8002/api/docs)
- **Health Check**: [http://127.0.0.1:8002/health](http://127.0.0.1:8002/health)

*(Note: Port 8002 is utilized to avoid local collisions with existing Docker processes on port 8000).*

---

## 4. Running the Test Suite

```powershell
cd backend
.\.venv\Scripts\python.exe -m pytest
```
*All 37 integration and unit tests execute against an in-memory SQLite database (`aiosqlite`).*

---

## 5. Render Cloud Production Deployment

- **Service ID**: `srv-dat3dj942hec73fb8ub0`
- **Live URL**: `https://verdictiq-backend-s5xo.onrender.com`
- **Build Command**: `pip install -r requirements.txt`
- **Start Command**: `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT`
