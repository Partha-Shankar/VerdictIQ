"""Settings page backend: password change, profile update, credits contract."""

from __future__ import annotations

import pytest
from httpx import AsyncClient

CURRENT = "TestPassword123!"


@pytest.mark.asyncio
async def test_change_password_then_login_with_new_password(client: AsyncClient, auth_headers: dict[str, str]) -> None:
    r = await client.post(
        "/api/auth/change-password",
        json={"currentPassword": CURRENT, "newPassword": "BrandNew456"},
        headers=auth_headers,
    )
    assert r.status_code == 204

    old = await client.post("/api/auth/login", json={"email": "advocate@example.com", "password": CURRENT})
    assert old.status_code == 401
    new = await client.post("/api/auth/login", json={"email": "advocate@example.com", "password": "BrandNew456"})
    assert new.status_code == 200


@pytest.mark.asyncio
async def test_change_password_wrong_current_is_400(client: AsyncClient, auth_headers: dict[str, str]) -> None:
    r = await client.post(
        "/api/auth/change-password",
        json={"currentPassword": "not-it", "newPassword": "BrandNew456"},
        headers=auth_headers,
    )
    assert r.status_code == 400
    assert "incorrect" in r.json()["detail"].lower()


@pytest.mark.asyncio
async def test_change_password_rejects_short_and_same(client: AsyncClient, auth_headers: dict[str, str]) -> None:
    short = await client.post(
        "/api/auth/change-password", json={"currentPassword": CURRENT, "newPassword": "short"}, headers=auth_headers
    )
    assert short.status_code == 422
    same = await client.post(
        "/api/auth/change-password", json={"currentPassword": CURRENT, "newPassword": CURRENT}, headers=auth_headers
    )
    assert same.status_code == 400


@pytest.mark.asyncio
async def test_change_password_requires_auth(client: AsyncClient) -> None:
    r = await client.post("/api/auth/change-password", json={"currentPassword": CURRENT, "newPassword": "BrandNew456"})
    assert r.status_code == 401


@pytest.mark.asyncio
async def test_profile_update_persists(client: AsyncClient, auth_headers: dict[str, str]) -> None:
    r = await client.put(
        "/api/profile",
        json={"firstName": "Asha", "organization": "District Court Bar", "practiceArea": "criminal"},
        headers=auth_headers,
    )
    assert r.status_code == 200
    me = (await client.get("/api/auth/me", headers=auth_headers)).json()
    assert me["firstName"] == "Asha"
    assert me["organization"] == "District Court Bar"
    assert me["practiceArea"] == "criminal"


@pytest.mark.asyncio
async def test_profile_update_rejects_unknown_practice_area(client: AsyncClient, auth_headers: dict[str, str]) -> None:
    r = await client.put("/api/profile", json={"practiceArea": "astrology"}, headers=auth_headers)
    assert r.status_code == 422


@pytest.mark.asyncio
async def test_credits_match_frontend_contract(client: AsyncClient, auth_headers: dict[str, str]) -> None:
    data = (await client.get("/api/profile/credits", headers=auth_headers)).json()
    assert {"used", "total", "plan", "resetsAt"} <= data.keys()
    assert isinstance(data["used"], int) and isinstance(data["total"], int)
    assert data["total"] >= data["used"]
    assert data["resetsAt"] is None  # no invented reset date
