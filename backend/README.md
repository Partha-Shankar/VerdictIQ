# LawAssist.ai Backend

Production-grade FastAPI backend for LawAssist.ai — AI-powered legal research for Indian advocates.

## Setup

```bash
cp .env.example .env
# Fill in .env values
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload
```
