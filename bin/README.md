# bin/ — archived files (not used by VerdictIQ v3)

Files moved here during the v3 clean-up (2026-11-19) instead of being deleted, so they stay easy to recover.
Nothing in `app/`, `backend/`, `indexer/` or the portal imports or reads anything in this folder.

| File | Why it was archived |
|---|---|
| `requirements.txt` (repo root) | Duplicate of `backend/requirements.txt`; Render and CI use the backend copy. |
| `backend/render.yaml` | Stale duplicate blueprint (still configured Celery/Redis). The real blueprint is `/render.yaml`. |
| `backend/runtime.txt` | Heroku-style file Render ignores; replaced by `backend/.python-version`. |
| `backend/_init_files.txt` | Old scaffolding note listing `__init__.py` files. |
| `backend/CONTRACT.md` | Pre-v3 API contract, superseded by the live OpenAPI docs (`/api/docs`) and `docs/`. |
| `backend/app/models/api_call_log.py` | Model never imported, so its table was never created; telemetry lives in `services/analytics/api_tracker.py`. |
| `app/src/App.css`, `app/src/index.css` | Vite template leftovers; the app's styles are `app/src/styles/index.css`. |
| `app/src/assets/react.svg`, `vite.svg`, `hero.png` | Template images never referenced by any component. |
| `app/public/icons.svg` | Never referenced. |

To restore a file: `git mv bin/<path> <path>`.
