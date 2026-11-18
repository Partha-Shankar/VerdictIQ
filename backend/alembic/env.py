"""
Alembic environment configuration.

Key points:
- Imports all models so autogenerate can detect schema changes.
- Reads DATABASE_URL_SYNC from environment (sync driver for Alembic).
- Runs in online mode by default.
"""

from __future__ import annotations

import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

# Load environment variables
from dotenv import load_dotenv
load_dotenv()

# ── Import models so Alembic can detect them ──────────────── #
from app.db.base import Base
import app.models  # noqa: F401 — imports all models into registry

# Alembic Config object (gives access to alembic.ini values)
config = context.config

# ── One source of truth: derive the sync URL from DATABASE_URL (app settings) ── #
from app.core.config import settings  # noqa: E402


def _sync_url(async_url: str) -> str:
    url = async_url.replace("postgresql+asyncpg://", "postgresql+psycopg2://").replace("sqlite+aiosqlite://", "sqlite://")
    if url.startswith("postgresql") and "neon.tech" in url and "sslmode=" not in url:
        url += ("&" if "?" in url else "?") + "sslmode=require"
    return url


database_url_sync = os.environ.get("DATABASE_URL_SYNC") or _sync_url(settings.database_url)
config.set_main_option("sqlalchemy.url", database_url_sync.replace("%", "%%"))

# Interpret the config file for Python logging.
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Metadata object for autogenerate
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """Run migrations in 'offline' mode (no DB connection needed)."""
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """Run migrations in 'online' mode (requires active DB connection)."""
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,
            compare_server_default=True,
            render_as_batch=connection.dialect.name == "sqlite",
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
