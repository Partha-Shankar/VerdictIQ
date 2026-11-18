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
async def test_pipeline_uses_case_index_with_embedding_scores(pipeline_env: None, monkeypatch, db_session: AsyncSession, test_user) -> None:
    from app.services.search import case_index_service as cis

    class FakeIndex:
        def is_configured(self) -> bool:
            return True

        async def search(self, query: str, limit_cases: int = 8, year_from=None):
            return [cis.CaseHit(
                case_id="SC-2014-1", title="ARNESH KUMAR versus STATE OF BIHAR", court="Supreme Court of India",
                decision_date="2014-07-02", citation="(2014) 8 SCC 273", judges=["C.K. Prasad"], disposal="allowed",
                provisions=["ipc:498a", "crpc:41", "crpc:438"], precedents_cited=[], rrf_score=1.0,
                passages=[cis.CasePassage("facts", "The appellant apprehends arrest under Section 498A IPC and Section 4 Dowry Prohibition Act."),
                          cis.CasePassage("ratio", "Police shall not automatically arrest when a case under Section 498A IPC is registered.")],
            )]

        def embed_dense(self, texts):
            return [[1.0, 0.0] if i < 2 else [0.9, 0.1] for i, _ in enumerate(texts)]  # cos ≈ 0.994

    monkeypatch.setattr(cis, "case_index_service", FakeIndex())
    sid = await _new_session(db_session, test_user.id)
    result = await research_pipeline.run_research_pipeline(sid)
    assert result["status"] == "complete"
    async with TestAsyncSessionLocal() as db:
        session = await ResearchSession.get_by_id(db, session_id=sid)
        idx = [j for j in session.judgments if j.source == "case_index"]
        assert idx and idx[0].citation == "(2014) 8 SCC 273" and idx[0].kanoon_id == "sc:SC-2014-1"
        import json as _json
        sim = _json.loads(idx[0].similarity_json)
        assert sim["evidence"]["method"] == "embedding-v1" and sim["scores"]["factual"] == 1.0
        assert "ipc:498a" in sim["evidence"]["sharedProvisions"]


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
