"""Find cases API: auth, search wiring, adding a found judgment to a matter (scored, de-duplicated)."""

from __future__ import annotations

from typing import Any

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.endpoints import cases as cases_ep
from app.models.session import ResearchSession
from app.services.search.kanoon_service import KanoonDocument, KanoonParagraph


@pytest.mark.asyncio
async def test_search_requires_sign_in(client: AsyncClient) -> None:
    res = await client.get("/api/cases/search?q=bail")
    assert res.status_code == 401


@pytest.mark.asyncio
async def test_search_returns_service_results(client: AsyncClient, auth_headers: dict[str, str], monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_search(q: str, **kw: Any) -> dict[str, Any]:
        return {"query": q, "recognised": [], "results": [{"id": "ik:1", "title": "A v. B"}], "sources": {"kanoon": "ok"}, "notes": [], "court": kw["court"]}

    monkeypatch.setattr(cases_ep.case_search_service, "search", fake_search)
    res = await client.get("/api/cases/search?q=bail&court=delhi&yearFrom=2015", headers=auth_headers)
    assert res.status_code == 200
    assert res.json()["results"][0]["title"] == "A v. B" and res.json()["court"] == "delhi"
    empty = await client.get("/api/cases/search?q=", headers=auth_headers)
    assert empty.status_code == 422


@pytest.mark.asyncio
async def test_add_found_judgment_to_matter(
    client: AsyncClient, auth_headers: dict[str, str], db_session: AsyncSession, test_user: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    s = ResearchSession(user_id=test_user.id, title="Bail", status="complete", case_facts="In-laws named in an FIR under Section 498A IPC fear arrest; anticipatory bail sought.")
    db_session.add(s)
    await db_session.commit()

    doc = KanoonDocument(
        kanoon_id="2982624", title="Arnesh Kumar vs State Of Bihar & Anr on 2 July, 2014", court="Supreme Court of India",
        decision_date="2014-07-02", indian_kanoon_url="https://indiankanoon.org/doc/2982624/",
        paragraphs=[KanoonParagraph(paragraph_number=i, text=t) for i, t in enumerate([
            "The petitioner apprehends his arrest in a case under Section 498-A IPC and Section 4 of the Dowry Prohibition Act.",
            "Arrest brings humiliation; no arrest should be made only because the offence is non-bailable and cognizable.",
            "Police officers shall not automatically arrest when a case under Section 498-A IPC is registered.",
        ], start=1)],
    )

    async def fake_fetch(tid: str, **kw: Any) -> KanoonDocument:
        assert tid == "2982624"
        return doc

    monkeypatch.setattr(cases_ep.case_search_service.kanoon, "fetch_document", fake_fetch)
    monkeypatch.setattr(cases_ep, "catalogue_match", lambda title, date: None)

    body = {"sessionId": s.id, "source": "kanoon", "ref": "2982624"}
    res = await client.post("/api/cases/add-to-matter", json=body, headers=auth_headers)
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["added"] is True and data["similarityScore"] > 0

    detail = (await client.get(f"/api/research/{s.id}", headers=auth_headers)).json()
    added = [j for j in detail["judgments"] if j["title"].startswith("Arnesh Kumar")]
    assert added and added[0]["source"] == "kanoon_user" and added[0]["indianKanoonUrl"].endswith("/2982624/")

    again = (await client.post("/api/cases/add-to-matter", json=body, headers=auth_headers)).json()
    assert again["alreadyInMatter"] is True


@pytest.mark.asyncio
async def test_cannot_add_while_matter_is_running(client: AsyncClient, auth_headers: dict[str, str], db_session: AsyncSession, test_user: Any) -> None:
    s = ResearchSession(user_id=test_user.id, title="Running", status="searching", case_facts="facts " * 10)
    db_session.add(s)
    await db_session.commit()
    res = await client.post("/api/cases/add-to-matter", json={"sessionId": s.id, "source": "kanoon", "ref": "1"}, headers=auth_headers)
    assert res.status_code == 409
