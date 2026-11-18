# 2026-09-29 — Local Development Run

## Prompt
> "run the project locally"

## Actions Performed

Started all three VerdictIQ services in local development mode:

| Service | Command | URL |
|---------|---------|-----|
| Astro Portal (Marketing/Docs) | `node ./node_modules/astro/bin/astro.mjs dev --background` | http://localhost:4321 |
| Vite Web App (`app/`) | `npm.cmd run dev` (from `app/` dir) | http://localhost:5173 |
| FastAPI Backend | `.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8002` (from `backend/` dir) | http://127.0.0.1:8002 |

## Notes
- All services started successfully.
- FastAPI backend logged a Redis connection failure (`redis://localhost:6379/0`) — Redis is not running locally. Celery background workers will be non-functional without Redis; core API endpoints should still respond.
- Astro portal uses `--background` flag (Astro's built-in backgrounding mechanism, per AGENTS.md).
- Vite app and FastAPI backend run as daemon tasks.
