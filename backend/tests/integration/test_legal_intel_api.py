"""
Integration tests for VerdictIQ Legal Intelligence Endpoints:
1. Court-Ready Written Submissions & Case Memo Generator.
2. Multidimensional Similarity Heatmap Matrix.
3. Grounded Precedent RAG Chat.
4. JurisConsult AI Global Copilot.
"""

from __future__ import annotations

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_get_chat_starters(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    response = await client.get("/api/chat/starters", headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "categories" in data
    assert len(data["categories"]) >= 3
    assert any(c["id"] == "bail_criminal" for c in data["categories"])


@pytest.mark.asyncio
async def test_jurisconsult_chat_general(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    payload = {
        "message": "What is the ratio decidendi in Arnesh Kumar v. State of Bihar?",
        "history": [],
    }
    response = await client.post("/api/chat", json=payload, headers=auth_headers)
    assert response.status_code == 200
    data = response.json()
    assert "answer" in data
    assert len(data["answer"]) > 20
    assert "suggestedFollowUps" in data


@pytest.mark.asyncio
async def test_research_session_features(
    client: AsyncClient,
    auth_headers: dict[str, str],
) -> None:
    # 1. Create a session
    create_res = await client.post(
        "/api/research",
        json={"caseFacts": "Petition under Section 438 CrPC seeking anticipatory bail for commercial fraud."},
        headers=auth_headers,
    )
    assert create_res.status_code == 200
    session_id = create_res.json()["sessionId"]

    # 2. Test Multidimensional Similarity Matrix
    sim_res = await client.get(
        f"/api/research/{session_id}/similarity-matrix",
        headers=auth_headers,
    )
    assert sim_res.status_code == 200
    sim_data = sim_res.json()
    assert "dimensions" in sim_data
    assert len(sim_data["dimensions"]) == 5
    assert "matrix" in sim_data

    # 3. Test Court-Ready Written Submissions & Case Memo Generator
    memo_res = await client.post(
        f"/api/research/{session_id}/court-memo",
        json={"courtType": "Supreme Court of India", "partySide": "Petitioner"},
        headers=auth_headers,
    )
    assert memo_res.status_code == 200
    memo_data = memo_res.json()
    assert "courtHeader" in memo_data
    assert "synopsis" in memo_data
    assert "submissions" in memo_data
    assert "fullDraftMarkdown" in memo_data

    # 4. Test Grounded RAG Chat with Precedents
    rag_res = await client.post(
        f"/api/research/{session_id}/chat",
        json={"message": "Can the investigating officer arrest without a Section 41A notice?"},
        headers=auth_headers,
    )
    assert rag_res.status_code == 200
    rag_data = rag_res.json()
    assert "answer" in rag_data
    assert "citations" in rag_data
    assert "suggestedFollowUps" in rag_data
