"""End-to-end test of the in-process research pipeline with fake Kanoon + fake LLM (no network)."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.session import ResearchSession
from app.services import research_pipeline
from tests.conftest import TestAsyncSessionLocal
from tests.fakes import FakeKanoon

FACTS = (
    "The applicant, a software engineer, apprehends arrest in an FIR under Section 498A IPC and Section 4 of the "
    "Dowry Prohibition Act filed by his wife after matrimonial discord. He seeks anticipatory bail under Section 438 CrPC."
)


@pytest.fixture
def pipeline_env(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(research_pipeline, "AsyncSessionLocal", TestAsyncSessionLocal)
    monkeypatch.setattr("app.services.search.kanoon_service.IndianKanoonService", FakeKanoon)


async def _new_session(db: AsyncSession, test_user_id: str, facts: str = FACTS) -> str:
    s = ResearchSession(user_id=test_user_id, title="t", status="idle", case_facts=facts)
    db.add(s)
    await db.commit()
    return s.id


@pytest.mark.asyncio
async def test_pipeline_completes_and_ranks_relevant_first(pipeline_env: None, db_session: AsyncSession, test_user) -> None:
    sid = await _new_session(db_session, test_user.id)
    result = await research_pipeline.run_research_pipeline(sid)
    assert result["status"] == "complete" and result["judgmentCount"] == 2

    async with TestAsyncSessionLocal() as db:
        session = await ResearchSession.get_by_id(db, session_id=sid)
        assert session is not None and session.status == "complete"
        judgments = sorted(session.judgments, key=lambda j: -j.similarity_score)
        top = judgments[0]
        assert top.kanoon_id == "111" and top.court == "Supreme Court of India" and top.decision_date
        assert top.similarity_score > judgments[1].similarity_score
        assert "learned Counsel" not in top.court  # regression: court never parsed from body text


@pytest.mark.asyncio
async def test_pipeline_errors_honestly_when_ai_down(
    pipeline_env: None, use_unavailable_llm: None, db_session: AsyncSession, test_user
) -> None:
    sid = await _new_session(db_session, test_user.id)
    result = await research_pipeline.run_research_pipeline(sid)
    assert result["status"] == "error"
    async with TestAsyncSessionLocal() as db:
        session = await ResearchSession.get_by_id(db, session_id=sid)
        assert session.status == "error" and "AI service is unavailable" in (session.error_message or "")
        assert session.judgments == []  # nothing fabricated
