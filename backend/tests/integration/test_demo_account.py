"""The shared demo account: can sign in, can't be locked or defaced, has a daily allowance."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from httpx import AsyncClient

from app.core.config import settings
from app.services.demo_account import ensure_demo_account, refresh_demo_quota


@pytest.fixture
async def demo_headers(client: AsyncClient, db_session, monkeypatch) -> dict[str, str]:
    # ensure_demo_account opens its own session; point it at the test database session factory.
    from contextlib import asynccontextmanager

    @asynccontextmanager
    async def _session():
        yield db_session

    monkeypatch.setattr("app.db.session.AsyncSessionLocal", _session)
    await ensure_demo_account()
    r = await client.post("/api/auth/login", json={"email": settings.demo_account_email, "password": settings.demo_account_password})
    assert r.status_code == 200, r.text
    assert r.json()["user"]["isDemo"] is True
    return {"Authorization": f"Bearer {r.json()['accessToken']}"}


@pytest.mark.asyncio
async def test_demo_password_and_profile_are_read_only(client: AsyncClient, demo_headers: dict[str, str]) -> None:
    pw = await client.post(
        "/api/auth/change-password",
        json={"currentPassword": settings.demo_account_password, "newPassword": "Hijacked999"},
        headers=demo_headers,
    )
    assert pw.status_code == 403
    prof = await client.put("/api/profile", json={"firstName": "Vandal"}, headers=demo_headers)
    assert prof.status_code == 403


@pytest.mark.asyncio
async def test_demo_allowance_is_daily(client: AsyncClient, demo_headers: dict[str, str]) -> None:
    data = (await client.get("/api/profile/credits", headers=demo_headers)).json()
    assert data["total"] == settings.demo_daily_research_limit
    assert data["resetsAt"]  # next midnight UTC


def test_quota_resets_after_reset_time() -> None:
    now = datetime(2026, 11, 19, 15, 0, tzinfo=UTC)
    user = SimpleNamespace(credits_used=30, credits_reset_at=(now - timedelta(minutes=1)).isoformat())
    refresh_demo_quota(user, now=now)
    assert user.credits_used == 0
    assert user.credits_reset_at.startswith("2026-11-20T00:00:00")
    refresh_demo_quota(user, now=now + timedelta(hours=1))  # same day: unchanged
    assert user.credits_reset_at.startswith("2026-11-20T00:00:00")


@pytest.mark.asyncio
async def test_regular_users_are_not_demo(client: AsyncClient, auth_headers: dict[str, str]) -> None:
    me = (await client.get("/api/auth/me", headers=auth_headers)).json()
    assert me["isDemo"] is False
