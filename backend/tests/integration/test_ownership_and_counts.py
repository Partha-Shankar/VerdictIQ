"""Bookmarks only for your own judgments, a dashboard count over every matter, and drafts that never invent counsel."""

from __future__ import annotations

import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import create_access_token
from app.models.session import Judgment, ResearchSession
from app.models.user import PracticeArea
from app.schemas.draft import DraftGenerateRequest, DraftModel
from app.services.user_service import UserService


def _judgment(session_id: str, n: int) -> Judgment:
    return Judgment(session_id=session_id, kanoon_id=f"k{n}", title=f"A v. B ({n})", court="Supreme Court of India",
                    citation="", decision_date="2020-01-01", indian_kanoon_url=f"https://indiankanoon.org/doc/{n}/")


async def _matter(db: AsyncSession, user_id: str, judgments: int) -> tuple[ResearchSession, list[Judgment]]:
    s = ResearchSession(user_id=user_id, title="m", status="complete", case_facts="facts of the matter " * 5)
    db.add(s)
    await db.flush()
    js = [_judgment(s.id, i) for i in range(judgments)]
    db.add_all(js)
    await db.commit()
    return s, js


@pytest.mark.asyncio
async def test_cannot_bookmark_another_users_judgment(client: AsyncClient, auth_headers: dict, db_session: AsyncSession, test_user) -> None:
    other = await UserService(db_session).create(email="other@example.com", password="TestPassword123!", first_name="O",
                                                 last_name="T", organization="", practice_area=PracticeArea.LITIGATION)
    await db_session.commit()
    _, theirs = await _matter(db_session, other.id, 1)
    _, mine = await _matter(db_session, test_user.id, 1)

    assert (await client.post("/api/bookmarks", json={"judgmentId": theirs[0].id}, headers=auth_headers)).status_code == 404
    assert (await client.post("/api/bookmarks", json={"judgmentId": mine[0].id}, headers=auth_headers)).status_code == 201
    listed = (await client.get("/api/bookmarks", headers=auth_headers)).json()
    assert listed["total"] == 1 and listed["items"][0]["judgmentId"] == mine[0].id
    # The owner can still bookmark their own judgment
    owner = {"Authorization": f"Bearer {create_access_token(user_id=other.id)}"}
    assert (await client.post("/api/bookmarks", json={"judgmentId": theirs[0].id}, headers=owner)).status_code == 201


@pytest.mark.asyncio
async def test_dashboard_counts_judgments_in_every_matter(client: AsyncClient, auth_headers: dict, db_session: AsyncSession, test_user) -> None:
    for _ in range(7):  # more matters than the five the dashboard lists
        await _matter(db_session, test_user.id, 3)
    stats = (await client.get("/api/dashboard", headers=auth_headers)).json()["stats"]
    assert stats["totalSessions"] == 7
    assert stats["totalJudgmentsRetrieved"] == 21


def test_drafts_have_no_sample_counsel() -> None:
    req = DraftGenerateRequest.model_json_schema()["properties"]
    for field in ("advocateName", "advocateEnrollment", "advocateAddress"):
        assert req[field].get("default") is None
        assert DraftModel.model_fields[field].default == "______"
