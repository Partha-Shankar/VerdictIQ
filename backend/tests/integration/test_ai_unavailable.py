"""When every LLM provider fails, AI endpoints must answer HTTP 503 — never a fabricated answer."""

import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_jurisconsult_returns_503_when_ai_down(client: AsyncClient, auth_headers: dict, use_unavailable_llm: None) -> None:
    res = await client.post("/api/chat", json={"message": "Explain Section 438 CrPC"}, headers=auth_headers)
    assert res.status_code == 503
    body = res.json()
    assert body["code"] == "AI_UNAVAILABLE" and "answer" not in body


@pytest.mark.asyncio
async def test_draft_generation_returns_503_when_ai_down(client: AsyncClient, auth_headers: dict, use_unavailable_llm: None) -> None:
    payload = {
        "draftType": "anticipatory_bail",
        "petitioner": "A",
        "respondent": "State",
        "caseFacts": "Applicant apprehends arrest under Section 498A IPC after matrimonial dispute.",
    }
    res = await client.post("/api/drafts/generate", json=payload, headers=auth_headers)
    assert res.status_code == 503


@pytest.mark.asyncio
async def test_jurisconsult_with_session_no_longer_crashes(client: AsyncClient, auth_headers: dict) -> None:
    create = await client.post(
        "/api/research",
        json={"caseFacts": "Applicant apprehends arrest under Section 498A IPC after matrimonial dispute with his wife."},
        headers=auth_headers,
    )
    sid = create.json()["sessionId"]
    res = await client.post(
        "/api/chat",
        json={"message": "hi", "sessionId": sid, "history": [{"role": "user", "content": "hi"}]},
        headers=auth_headers,
    )
    assert res.status_code == 200 and res.json()["answer"]
