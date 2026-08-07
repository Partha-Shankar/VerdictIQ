"""
SQLAlchemy 2.0 async engine and session factory.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from typing import Any

from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# ── Engine ─────────────────────────────────────────────────── #
# NullPool is used for Neon serverless Postgres which manages
# its own connection pooling.  Switch to AsyncAdaptedQueuePool
# for long-running servers with persistent DB connections.
# Clean sslmode query param from asyncpg URL if present
db_url = settings.database_url
if "?" in db_url:
    db_url = db_url.split("?")[0]

is_sqlite = "sqlite" in db_url
engine_kwargs: dict[str, Any] = {
    "echo": settings.db_echo,
    "future": True,
}
if not is_sqlite:
    engine_kwargs.update({
        "pool_pre_ping": True,
        "pool_size": settings.db_pool_size,
        "max_overflow": settings.db_max_overflow,
        "pool_timeout": settings.db_pool_timeout,
    })
if "neon.tech" in db_url:
    engine_kwargs["connect_args"] = {"ssl": True}

engine = create_async_engine(db_url, **engine_kwargs)

# ── Session factory ────────────────────────────────────────── #
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,      # keep objects usable after commit
    autoflush=False,
    autocommit=False,
)


# ── FastAPI dependency ─────────────────────────────────────── #
async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Yield an async database session.
    Commits on success, rolls back on exception, always closes.

    Usage in FastAPI endpoint:
        db: AsyncSession = Depends(get_db)
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
