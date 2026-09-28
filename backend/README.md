# VerdictIQ Backend

FastAPI backend for VerdictIQ — AI-powered legal precedent retrieval and jurisprudential reasoning for Indian law.

## Setup

```bash
cp .env.example .env
# Fill in .env values
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload
```
