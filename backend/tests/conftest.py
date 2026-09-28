"""
Pytest configuration and fixtures.
Uses async SQLite (aiosqlite) in-memory database for fast, isolated test runs.
"""

from __future__ import annotations

import os

# Ensure test environment uses development settings (HTTP cookies, etc.)
os.environ["APP_ENV"] = "development"
os.environ["COOKIE_SECURE"] = "false"

from collections.abc import AsyncGenerator

import pytest_asyncio
from app.api.v1.deps import get_db
from app.core.security import create_access_token
from app.db.base import Base
from app.main import create_app
from app.models.user import PracticeArea, User
from app.services.user_service import UserService
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# In-memory SQLite async database engine for testing
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

test_engine = create_async_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
)

TestAsyncSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


@pytest_asyncio.fixture(scope="function", autouse=True)
async def prepare_database() -> AsyncGenerator[None, None]:
    """Create database tables before each test and drop after."""
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async test database session."""
    async with TestAsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """Yield an HTTPX AsyncClient wired to the FastAPI app with DB override."""
    app = create_app()

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


@pytest_asyncio.fixture
async def test_user(db_session: AsyncSession) -> User:
    """Create a default test user in the database."""
    user_service = UserService(db_session)
    user = await user_service.create(
        email="advocate@example.com",
        password="TestPassword123!",
        first_name="Rajesh",
        last_name="Sharma",
        organization="Sharma & Associates",
        practice_area=PracticeArea.LITIGATION,
    )
    await db_session.commit()
    return user


@pytest_asyncio.fixture
async def auth_headers(test_user: User) -> dict[str, str]:
    """Return valid Authorization Bearer token header dict for test_user."""
    token = create_access_token(user_id=test_user.id)
    return {"Authorization": f"Bearer {token}"}
