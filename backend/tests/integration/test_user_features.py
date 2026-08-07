"""
Integration tests for Dashboard, Bookmarks, and Profile API endpoints.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_get_dashboard_summary(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    response = await client.get("/api/dashboard", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "totalResearches" in data
    assert "savedPrecedents" in data
    assert "activeSearches" in data
    assert "monthlyUsage" in data
    assert "monthlyLimit" in data
    assert "recentActivity" in data


@pytest.mark.asyncio
async def test_list_bookmarks_empty(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    response = await client.get("/api/bookmarks", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert data["total"] >= 0


@pytest.mark.asyncio
async def test_get_and_update_profile(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    # Get profile
    res_get = await client.get("/api/profile", headers=auth_headers)
    assert res_get.status_code == 200
    profile = res_get.json()
    assert "email" in profile

    # Update profile
    payload = {
        "organization": "Supreme Court Bar Association",
        "practiceArea": "corporate",
    }
    res_put = await client.put("/api/profile", json=payload, headers=auth_headers)
    assert res_put.status_code == 200
    updated = res_put.json()
    assert updated["organization"] == "Supreme Court Bar Association"
    assert updated["practiceArea"] == "corporate"


@pytest.mark.asyncio
async def test_get_credits_usage(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    response = await client.get("/api/profile/credits", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "plan" in data
    assert "creditsUsed" in data
    assert "monthlyLimit" in data
    assert "creditsRemaining" in data
