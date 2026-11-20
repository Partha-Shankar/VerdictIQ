"""
Find cases: search by keywords, party, judge, case number or citation; read a judgment; add it to a matter.

  GET  /cases/search?q=&court=&yearFrom=&yearTo=&judge=&page=
  GET  /cases/courts
  GET  /cases/sc/{key}              Supreme Court catalogue record (AWS Open Data / eSCR) + official links
  GET  /cases/sc/{key}/text         its full text and citations, located on Indian Kanoon
  GET  /cases/kanoon/{tid}          an Indian Kanoon judgment with what it cites and who cites it
  GET  /cases/kanoon/{tid}/fragments?q=
  POST /cases/add-to-matter         {sessionId, source: "sc" | "kanoon", ref}
"""

from __future__ import annotations

import asyncio
import json
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.http_cache import public_cache
from app.core.server_cache import server_cache
from app.api.v1.deps import get_current_user
from app.core.logging import get_logger
from app.db.session import get_db
from app.models.session import Judgment, ResearchSession
from app.models.user import User
from app.services.search.case_search_service import (
    case_search_service,
    catalogue_get,
    catalogue_match,
    judgment_json_for,
)
from app.services.search.exceptions import KanoonException, KanoonNotFoundError, KanoonRateLimitError

logger = get_logger(__name__)
router = APIRouter(prefix="/cases", tags=["Find cases"])

COURTS = [
    {"id": "sc_hc", "label": "Supreme Court + High Courts"},
    {"id": "sc", "label": "Supreme Court"},
    {"id": "hc", "label": "All High Courts"},
    {"id": "all", "label": "All courts"},
    {"id": "delhi", "label": "Delhi High Court"},
    {"id": "bombay", "label": "Bombay High Court"},
    {"id": "chennai", "label": "Madras High Court"},
    {"id": "kolkata", "label": "Calcutta High Court"},
    {"id": "allahabad", "label": "Allahabad High Court"},
    {"id": "karnataka", "label": "Karnataka High Court"},
    {"id": "kerala", "label": "Kerala High Court"},
    {"id": "gujarat", "label": "Gujarat High Court"},
    {"id": "punjab", "label": "Punjab and Haryana High Court"},
    {"id": "rajasthan", "label": "Rajasthan High Court"},
    {"id": "madhyapradesh", "label": "Madhya Pradesh High Court"},
    {"id": "patna", "label": "Patna High Court"},
    {"id": "telangana", "label": "Telangana High Court"},
    {"id": "andhra", "label": "Andhra Pradesh High Court"},
    {"id": "orissa", "label": "Orissa High Court"},
    {"id": "jharkhand", "label": "Jharkhand High Court"},
    {"id": "chattisgarh", "label": "Chhattisgarh High Court"},
    {"id": "gauhati", "label": "Gauhati High Court"},
    {"id": "himachal_pradesh", "label": "Himachal Pradesh High Court"},
    {"id": "uttaranchal", "label": "Uttarakhand High Court"},
    {"id": "jammu", "label": "Jammu & Kashmir High Court"},
]


def _kanoon_http_error(exc: KanoonException) -> HTTPException:
    if isinstance(exc, KanoonNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="That judgment was not found on Indian Kanoon.")
    if isinstance(exc, KanoonRateLimitError):
        return HTTPException(status_code=status.HTTP_429_TOO_MANY_REQUESTS, detail=str(exc.message if hasattr(exc, "message") else exc))
    return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="Indian Kanoon could not be reached just now. Please retry shortly.")


# Caching:
#  - public, user-independent data from open sources (court list, the AWS Open Data SC catalogue) is
#    marked `public`, so the Pages proxy serves it from Cloudflare's edge without waking the backend;
#  - anything that spends Indian Kanoon budget stays behind sign-in, is cached server-side, and is
#    marked `private` so only the caller's own browser reuses it.
PRIVATE_HOUR = "private, max-age=3600"
SEARCH_TTL = 1800


@router.get("/courts", summary="Court filters for case search", dependencies=[Depends(public_cache(max_age=86400, s_maxage=604800))])
async def courts() -> dict[str, Any]:
    return {"courts": COURTS}


@router.get("/search", summary="Search cases by keywords, party, judge, case number or citation")
async def search_cases(
    response: Response,
    q: str = Query("", max_length=500),
    court: str = Query("sc_hc", max_length=30),
    yearFrom: int | None = Query(None, ge=1947, le=2100),  # noqa: N803
    yearTo: int | None = Query(None, ge=1947, le=2100),  # noqa: N803
    judge: str | None = Query(None, max_length=80),
    page: int = Query(0, ge=0, le=20),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    if not (q.strip() or (judge or "").strip()):
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Type keywords, a party name, a case number or a citation.")
    judge_name = (judge or "").strip() or None
    key = json.dumps([q.strip().lower(), court, yearFrom, yearTo, (judge_name or "").lower(), page])
    cached = await server_cache.get_async("cases:search", key)
    if cached is None:
        cached = await case_search_service.search(q, court=court, year_from=yearFrom, year_to=yearTo, judge=judge_name, page=page)
        # Keep only complete answers: a source that was down or out of budget should be retried next time.
        if all(v == "ok" for v in (cached.get("sources") or {}).values()):
            await server_cache.set_async("cases:search", key, cached, ttl_seconds=SEARCH_TTL)
    response.headers["Cache-Control"] = "private, max-age=600"
    return cached


@router.get(
    "/sc/{key}",
    summary="A Supreme Court judgment from the official catalogue (AWS Open Data; public)",
    dependencies=[Depends(public_cache(max_age=86400, s_maxage=604800))],
)
async def sc_case(key: str) -> dict[str, Any]:
    data = await case_search_service.sc_detail(key)
    if data is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="That judgment is not in the Supreme Court catalogue.")
    return data


@router.get("/sc/{key}/text", summary="Full text of a catalogue judgment (via Indian Kanoon)")
async def sc_case_text(key: str, response: Response, current_user: User = Depends(get_current_user)) -> dict[str, Any]:
    try:
        data = await case_search_service.sc_full_text(key)
        response.headers["Cache-Control"] = PRIVATE_HOUR
        return data
    except KanoonException as exc:
        raise _kanoon_http_error(exc) from exc


@router.get("/kanoon/{tid}", summary="An Indian Kanoon judgment with its citations")
async def kanoon_case(tid: str, response: Response, current_user: User = Depends(get_current_user)) -> dict[str, Any]:
    if not tid.isdigit():
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid Indian Kanoon id.")
    try:
        data = await case_search_service.kanoon_detail(tid)
        response.headers["Cache-Control"] = PRIVATE_HOUR
        return data
    except KanoonException as exc:
        raise _kanoon_http_error(exc) from exc


@router.get("/kanoon/{tid}/fragments", summary="Passages of a judgment matching a query")
async def kanoon_fragments(
    tid: str, response: Response, q: str = Query(..., min_length=2, max_length=300), current_user: User = Depends(get_current_user)
) -> dict[str, Any]:
    if not tid.isdigit():
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid Indian Kanoon id.")
    try:
        data = {"fragments": await case_search_service.fragments(tid, q)}
        response.headers["Cache-Control"] = PRIVATE_HOUR
        return data
    except KanoonException as exc:
        raise _kanoon_http_error(exc) from exc


class AddToMatterRequest(BaseModel):
    sessionId: str = Field(..., min_length=1, max_length=64)  # noqa: N815
    source: Literal["sc", "kanoon"]
    ref: str = Field(..., min_length=1, max_length=64)


@router.post("/add-to-matter", summary="Add a judgment found in case search to a research matter")
async def add_to_matter(
    body: AddToMatterRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict[str, Any]:
    from app.services.ai import AIRequest, create_ai_provider
    from app.services.legal_intel_service import precedent_text, session_issue_context
    from app.services.research_pipeline import SUMMARY_PROMPT
    from app.services.scoring import score_precedents

    session = await ResearchSession.get_by_id_and_user(db, session_id=body.sessionId, user_id=current_user.id)
    if session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="That research matter was not found.")
    if session.status not in ("complete", "completed"):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The matter is still being researched — add cases once it finishes.")

    key = (f"sc:{body.ref}" if body.source == "sc" else body.ref)[:100]
    for existing in session.judgments or []:
        if existing.kanoon_id == key:
            return {"added": False, "alreadyInMatter": True, "judgmentId": existing.id}

    doc = None
    payload: dict[str, Any] | None = None
    try:
        if body.source == "kanoon":
            if not body.ref.isdigit():
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid Indian Kanoon id.")
            doc = await case_search_service.kanoon.fetch_document(body.ref)
            if "supreme court" in (doc.court or "").lower():
                try:
                    payload = await asyncio.to_thread(catalogue_match, doc.title, doc.decision_date)
                except Exception:  # noqa: BLE001
                    payload = None
        else:
            payload = await asyncio.to_thread(catalogue_get, body.ref)
            if not payload:
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="That judgment is not in the Supreme Court catalogue.")
            try:
                full = await case_search_service.sc_full_text(body.ref)
                if full.get("found") and full.get("kanoonId"):
                    doc = await case_search_service.kanoon.fetch_document(str(full["kanoonId"]))
            except KanoonException:
                doc = None  # the official headnote is used instead
    except KanoonException as exc:
        raise _kanoon_http_error(exc) from exc

    fields = judgment_json_for(doc, payload, session.case_facts or "")
    j = Judgment(
        session_id=session.id,
        kanoon_id=key,
        title=(fields["title"] or "Untitled judgment")[:1000],
        court=(fields["court"] or "Court not stated")[:300],
        judges_json=json.dumps(list(fields["judges"] or [])[:7]),
        citation=fields["citation"][:500],
        decision_date=(fields["date"] or "")[:30],
        indian_kanoon_url=(fields["url"] or "")[:500],
        similarity_score=0.0,
        ai_summary="",
        important_paragraphs_json=fields["paragraphs"],
        legal_issues_json="[]",
        why_it_matches="",
        source="sc_user" if body.source == "sc" else "kanoon_user",
    )

    # A short summary of the judgment from its own text (skipped honestly when no AI provider is up).
    paras = json.loads(fields["paragraphs"] or "[]")
    if paras:
        excerpt = "\n".join(f"[{p['paragraph_number']}] {p['text'][:700]}" for p in paras)[:4500]
        try:
            summ = await asyncio.wait_for(
                create_ai_provider().generate_json(
                    AIRequest(
                        prompt=SUMMARY_PROMPT.format(
                            facts=(session.case_facts or "")[:1200], title=j.title, court=j.court, date=j.decision_date or "date n/a", paras=excerpt
                        ),
                        system_prompt="You summarise Indian judgments faithfully. Output valid JSON only.",
                        temperature=0.1,
                        max_tokens=600,
                        metadata={"purpose": "judgment_summary"},
                    )
                ),
                timeout=45,
            )
            j.ai_summary = str(summ.get("aiSummary") or "")[:2000]
            j.why_it_matches = str(summ.get("whyItMatches") or "")[:2000]
            j.legal_issues_json = json.dumps([str(x) for x in (summ.get("legalIssues") or [])][:3])
        except Exception as exc:  # noqa: BLE001
            logger.info("Summary for added judgment skipped", error=str(exc)[:160])

    issues, sections = session_issue_context(session)
    result = score_precedents(session.case_facts or "", issues, sections, [precedent_text(j)])[0]
    j.similarity_score = result.composite
    j.similarity_json = json.dumps({"scores": result.scores, "composite": result.composite, "evidence": result.evidence})

    session.judgments.append(j)  # keeps the loaded matter consistent within this request, too
    db.add(j)
    session.judgment_count = (session.judgment_count or 0) + 1
    await db.commit()
    return {"added": True, "judgmentId": j.id, "similarityScore": round(result.composite, 1), "title": j.title}
