"""
Uvicorn entry point — run with:
    python -m app          (module mode)
    uvicorn app.main:app   (direct)
"""

from app.main import create_app

app = create_app()
