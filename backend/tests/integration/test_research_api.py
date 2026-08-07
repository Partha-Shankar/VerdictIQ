"""
Integration tests for Research Session API endpoints.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_create_text_research_session(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    payload = {
        "caseFacts": (
            "Advocate client accused of commercial fraud under Section 420 IPC "
            "and seeks anticipatory bail under Section 438 CrPC."
        ),
    }
    response = await client.post("/api/research", json=payload, headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "sessionId" in data
    assert len(data["sessionId"]) > 10


@pytest.mark.asyncio
async def test_get_research_session_detail(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    payload = {
        "caseFacts": (
            "Test case facts for detail endpoint verification with more than "
            "fifty characters requirement satisfied cleanly."
        ),
    }
    res_create = await client.post("/api/research", json=payload, headers=auth_headers)
    assert res_create.status_code == 200
    session_id = res_create.json()["sessionId"]

    response = await client.get(f"/api/research/{session_id}", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == session_id
    assert data["status"] in ["idle", "understanding", "complete"]
    assert "judgments" in data


@pytest.mark.asyncio
async def test_list_research_sessions(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    response = await client.get("/api/research?page=1&limit=10", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "items" in data
    assert "total" in data
    assert "page" in data
    assert data["page"] == 1


@pytest.mark.asyncio
async def test_delete_research_session(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    payload = {
        "caseFacts": (
            "Session to be deleted after creation test with more than "
            "fifty characters requirement satisfied cleanly."
        ),
    }

    res_create = await client.post("/api/research", json=payload, headers=auth_headers)
    assert res_create.status_code == 200
    session_id = res_create.json()["sessionId"]

    res_del = await client.delete(f"/api/research/{session_id}", headers=auth_headers)
    assert res_del.status_code == 204

    res_get = await client.get(f"/api/research/{session_id}", headers=auth_headers)
    assert res_get.status_code == 404
