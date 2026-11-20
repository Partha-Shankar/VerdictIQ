"""
Research pipeline — VerdictIQ v3 (replaces the Celery task).

Runs in-process as one asyncio task per session; progress lives in the database
(`research_sessions.status`), so the SSE endpoint and polling read the same truth.

Stages: understanding → extracting → querying → searching → retrieving → ranking →
summarizing → complete | error.

Honesty rules: no hard-coded "default" legal analysis, no invented precedents, no
made-up scores. If the AI cannot analyse the facts, the session ends in `error`
with a clear message. Similarity scores come from services.scoring (measured).
"""

from __future__ import annotations

import asyncio
import json
from dataclasses import dataclass, field
from typing import Any, cast

from app.core.logging import get_logger
from app.db.session import AsyncSessionLocal
from app.models.session import Judgment, ResearchSession
from app.services.ai import AIRequest, AIUnavailableError, create_ai_provider
from app.services.scoring import PrecedentText, score_precedents
from app.services.scoring.similarity import tokenize

logger = get_logger(__name__)

STAGE_PROGRESS: dict[str, tuple[int, str]] = {
    "idle": (0, "Queued"),
    "understanding": (10, "Reading your case facts..."),
    "extracting": (25, "Identifying legal issues and provisions..."),
    "querying": (40, "Formulating search queries..."),
    "searching": (55, "Searching the case index and Indian Kanoon..."),
    "retrieving": (68, "Retrieving judgments..."),
    "ranking": (80, "Measuring similarity to your facts..."),
    "summarizing": (92, "Summarising the most relevant judgments..."),
    "complete": (100, "Research complete"),
    "error": (100, "Research failed"),
}
TERMINAL = {"complete", "error"}
MAX_CANDIDATES = 20
MAX_JUDGMENTS = 6
INDEX_CASES = 8

_running: set[asyncio.Task[Any]] = set()


def launch(session_id: str) -> None:
    """Start the pipeline for a session exactly once (keeps a strong ref to the task)."""
    task = asyncio.create_task(run_research_pipeline(session_id), name=f"research:{session_id}")
    _running.add(task)
    task.add_done_callback(_running.discard)


async def mark_interrupted_sessions() -> int:
    """On startup, sessions left mid-pipeline (e.g. after a restart) are marked as errors."""
    from sqlalchemy import update

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            update(ResearchSession)
            .where(ResearchSession.status.not_in(["complete", "error", "idle"]))
            .values(status="error", error_message="The server restarted while this research was running. Please run it again.")
        )
        await db.commit()
        return int(result.rowcount or 0)


ANALYSIS_PROMPT = """Analyse these Indian case facts. Return JSON with keys:
caseType (string), legalIssues (list of strings, phrased as questions), relevantActs (list),
relevantSections (list, e.g. "Section 438 CrPC"), keywords (list of 3-8 short legal phrases),
proceedingStage (one of: anticipatory_bail, regular_bail, quashing, trial, appeal, writ, civil_suit, cheque_dishonour, other),
reliefSought (string), searchQueries (list of 2-3 short Indian Kanoon queries; plain words or quoted phrases, no field operators).
Only use information present in the facts; do not invent dates, names or sections.

FACTS:
{facts}"""

SUMMARY_PROMPT = """Case facts (user):
{facts}

Judgment: {title} ({court}, {date})
Numbered paragraphs (excerpt):
{paras}

Return JSON with keys:
aiSummary (2-3 sentences: what the court decided, using only the excerpt),
whyItMatches (1-2 sentences linking the judgment to the user's facts; say plainly if it is only loosely related),
legalIssues (list of 1-3 strings),
keyParagraphs (list of up to 3 paragraph numbers from the excerpt that state the holding),
relevance ("high" = same offence/provision AND same procedural stage as the user's case;
           "medium" = same area of law or same provision at a different stage;
           "low" = only incidental overlap).
Do not invent anything not in the excerpt."""
RELEVANCE_RANK = {"high": 2, "medium": 1, "low": 0}
FETCH_COUNT = 7  # fetch a few extra so clearly irrelevant judgments can be dropped


@dataclass
class Candidate:
    """A precedent candidate from either source, normalised for scoring/summarising."""

    source: str                      # "case_index" | "kanoon"
    key: str                         # stored as Judgment.kanoon_id ("sc:<case_id>" for index hits)
    title: str
    court: str
    date: str
    citation: str = ""
    judges: list[str] = field(default_factory=list)
    url: str = ""
    paragraphs: list[dict[str, Any]] = field(default_factory=list)  # {paragraph_number, text, relevance_note, role}
    provisions: list[str] = field(default_factory=list)
    semantic: dict[str, float | None] | None = None
    headline: str = ""


ROLE_NOTES = {
    "facts": "Facts", "issues": "Issues", "arguments": "Arguments", "analysis": "Court's analysis",
    "ratio": "Ratio (court's holding)", "ruling": "Operative order", "headnote": "Headnote", "other": "Passage",
}


def _from_index(hit: Any) -> Candidate:
    order = {"facts": 0, "issues": 1, "ratio": 2, "analysis": 3, "ruling": 4, "headnote": 5}
    passages = sorted(hit.passages, key=lambda ps: order.get(ps.chunk_type, 9))
    return Candidate(
        source="case_index",
        key=f"sc:{hit.case_id}",
        title=hit.title,
        court=hit.court or "Supreme Court of India",
        date=hit.decision_date,
        citation=hit.citation,
        judges=hit.judges,
        url=hit.kanoon_search_url,
        paragraphs=[
            {"paragraph_number": i + 1, "text": ps.text[:1500], "relevance_note": ROLE_NOTES.get(ps.chunk_type, "Passage"), "role": ps.chunk_type}
            for i, ps in enumerate(passages)
        ],
        provisions=hit.provisions,
    )


def _excerpt(cand: Candidate) -> str:
    lines = []
    for pp in cand.paragraphs:
        label = f" ({pp['relevance_note']})" if cand.source == "case_index" else ""
        lines.append(f"[{pp['paragraph_number']}]{label} {pp['text'][:700]}")
    return "\n".join(lines)[:4500]


async def run_research_pipeline(session_id: str) -> dict[str, Any]:
    from app.services.search.case_index_service import CaseIndexUnavailable, case_index_service
    from app.services.search.kanoon_service import IndianKanoonService

    ai = create_ai_provider()
    kanoon = IndianKanoonService()

    async with AsyncSessionLocal() as db:
        session = await ResearchSession.get_by_id(db, session_id=session_id)
        if session is None:
            logger.error("Research session not found", session_id=session_id)
            return {"status": "error", "message": "Session not found"}

        async def stage(name: str) -> None:
            session.status = cast(Any, name)
            await db.commit()

        async def fail(message: str) -> dict[str, Any]:
            session.status = cast(Any, "error")
            session.error_message = message
            await db.commit()
            logger.warning("Research pipeline failed", session_id=session_id, reason=message)
            return {"status": "error", "message": message}

        try:
            await stage("understanding")
            facts = (session.case_facts or "").strip()
            if len(facts) < 30:
                return await fail("No usable case facts were provided.")

            # ── Extracting ──────────────────────────────────────────── #
            await stage("extracting")
            try:
                analysis = await ai.generate_json(
                    AIRequest(
                        prompt=ANALYSIS_PROMPT.format(facts=facts[:4000]),
                        system_prompt="You are an Indian legal research analyst. Output valid JSON only.",
                        temperature=0.1,
                        max_tokens=1200,
                        metadata={"purpose": "issue_extraction"},
                    )
                )
            except AIUnavailableError:
                return await fail("The AI service is unavailable, so the facts could not be analysed. Please retry shortly.")
            session.ai_analysis_json = json.dumps(analysis)
            if analysis.get("caseType"):
                session.title = str(analysis.get("caseType"))[:120] + " — " + facts[:60].rstrip() + "..."
            issues_text = " ".join(str(x) for x in (analysis.get("legalIssues") or []) + (analysis.get("keywords") or []))
            sections = [str(x) for x in (analysis.get("relevantSections") or []) + (analysis.get("relevantActs") or [])]

            # ── Querying ────────────────────────────────────────────── #
            await stage("querying")
            queries = [str(q).strip() for q in (analysis.get("searchQueries") or []) if str(q).strip()][:3]
            if not queries:
                kw = [str(k) for k in (analysis.get("keywords") or [])][:4]
                if kw:
                    queries = [" ".join(kw)]

            # ── Searching: VerdictIQ SC index first, Indian Kanoon as supplement ── #
            await stage("searching")
            candidates: list[Candidate] = []
            index_ok = False
            if case_index_service.is_configured():
                try:
                    hits = await case_index_service.search(f"{facts[:1500]} {issues_text}", limit_cases=INDEX_CASES)
                    candidates += [_from_index(h) for h in hits]
                    index_ok = True
                except CaseIndexUnavailable as exc:
                    logger.warning("Case index unavailable; using Indian Kanoon only", error=str(exc)[:200])

            kanoon_items: dict[str, Any] = {}
            kanoon_errors = 0
            for q in (queries if len(candidates) < 6 else queries[:1]):
                try:
                    # Precedents only: Supreme Court and High Court judgments (no bare statute pages,
                    # tribunal orders or district-court noise).
                    for item in await kanoon.search(query=q, pagenum=0, doctypes="supremecourt,highcourts"):
                        kanoon_items.setdefault(item.kanoon_id, item)
                except Exception as exc:  # noqa: BLE001
                    kanoon_errors += 1
                    logger.warning("Kanoon search failed", query=q, error=str(exc)[:200])
                    break  # one failure is enough: don't stall the user on a slow/down service
            if not candidates and not kanoon_items:
                if not index_ok and kanoon_errors:
                    return await fail("The case-law search services could not be reached. Please retry shortly.")
                session.status = cast(Any, "complete")
                session.judgment_count = 0
                session.error_message = "No judgments matched this matter."
                await db.commit()
                return {"status": "complete", "judgmentCount": 0}

            # ── Retrieving: fetch the best few Kanoon documents (index hits already carry passages) ── #
            await stage("retrieving")
            sem = asyncio.Semaphore(2)  # free-tier LLM/Kanoon limits: keep bursts small
            if kanoon_items:
                k_list = list(kanoon_items.values())[:MAX_CANDIDATES]
                pre = score_precedents(
                    facts, issues_text, sections,
                    [PrecedentText(id=c.kanoon_id, title=c.title, body=f"{c.title} {c.headline}", holding=c.headline, court=c.court) for c in k_list],
                )
                ranked = sorted(
                    zip(k_list, pre, strict=True),
                    key=lambda x: (x[1].composite, "supreme court" in x[0].court.lower(), x[0].num_cited_by),
                    reverse=True,
                )
                n_fetch = max(2, FETCH_COUNT - len(candidates))

                async def fetch(c: Any) -> Candidate:
                    async with sem:
                        try:
                            doc = await kanoon.fetch_document(c.kanoon_id)
                        except Exception as exc:  # noqa: BLE001
                            logger.warning("Kanoon document fetch failed", kanoon_id=c.kanoon_id, error=str(exc)[:200])
                            doc = None
                    paras = [pp.model_dump() for pp in (doc.paragraphs if doc else [])]
                    return Candidate(
                        source="kanoon",
                        key=c.kanoon_id,
                        title=(doc.title if doc else c.title),
                        court=((doc.court if doc else "") or c.court or "Court not stated"),
                        date=((doc.decision_date if doc else "") or c.decision_date),
                        citation=(doc.citation if doc else ""),
                        judges=(doc.judges if doc else ([c.bench] if c.bench else [])),
                        url=c.doc_url,
                        paragraphs=paras,
                        headline=c.headline,
                    )

                candidates += await asyncio.gather(*(fetch(c) for c, _ in ranked[:n_fetch]))

            # ── Ranking: embedding similarity facts↔FACTS, issues↔RATIO for index passages ── #
            await stage("ranking")
            fact_terms = set(tokenize(facts + " " + issues_text))
            for cand in candidates:
                if cand.source == "kanoon" and cand.paragraphs:
                    top = sorted(cand.paragraphs, key=lambda pp: len(fact_terms & set(tokenize(pp["text"]))), reverse=True)[:3]
                    head = cand.paragraphs[:4]
                    cand.paragraphs = head + [pp for pp in top if pp not in head] + [pp for pp in cand.paragraphs[-3:] if pp not in head and pp not in top]
            await asyncio.to_thread(_attach_semantic, candidates, facts, issues_text)

            # ── Summarizing ─────────────────────────────────────────── #
            await stage("summarizing")

            async def summarise(cand: Candidate) -> dict[str, Any]:
                if not cand.paragraphs:
                    return {}
                async with sem:
                    try:
                        return await ai.generate_json(
                            AIRequest(
                                prompt=SUMMARY_PROMPT.format(
                                    facts=facts[:1200], title=cand.title, court=cand.court or "court n/a",
                                    date=cand.date or "date n/a", paras=_excerpt(cand),
                                ),
                                system_prompt="You summarise Indian judgments faithfully. Output valid JSON only.",
                                temperature=0.1,
                                max_tokens=700,
                                metadata={"purpose": "judgment_summary"},
                            )
                        )
                    except Exception as exc:  # noqa: BLE001
                        logger.warning("Judgment summary failed", key=cand.key, error=str(exc)[:200])
                        return {}

            summaries = await asyncio.gather(*(summarise(c) for c in candidates))

            # Measured 5-D similarity on the text we store (embedding-based where passages exist).
            body_roles = (None, "facts", "issues", "headnote", "analysis", "arguments", "other")
            hold_roles = (None, "ratio", "ruling")
            stored_texts = [
                PrecedentText(
                    id=c.key,
                    title=c.title,
                    body=f"{summ.get('aiSummary', '')} " + " ".join(pp["text"] for pp in c.paragraphs if pp.get("role") in body_roles),
                    # Never score against "whyItMatches": the model wrote it *about the user's facts*, so it
                    # echoes them and would inflate the overlap. Score only the judgment's own text.
                    holding=" ".join(pp["text"] for pp in c.paragraphs if pp.get("role") in hold_roles) or str(summ.get("aiSummary", "")),
                    court=c.court,
                )
                for c, summ in zip(candidates, summaries, strict=True)
            ]
            scored = score_precedents(
                facts, issues_text, sections, stored_texts,
                semantic=[c.semantic for c in candidates],
                extra_provisions=[c.provisions for c in candidates],
            )

            rows = []
            for cand, summ, res in zip(candidates, summaries, scored, strict=True):
                by_no = {pp["paragraph_number"]: pp for pp in cand.paragraphs}
                key_nos = [n for n in (summ.get("keyParagraphs") or []) if isinstance(n, int) and n in by_no][:3]
                if cand.source == "case_index":
                    key_paras = cand.paragraphs  # facts / ratio / ruling passages, already short and labelled
                else:
                    key_paras = [by_no[n] for n in key_nos] or cand.paragraphs[:3]
                j = Judgment(
                    session_id=session.id,
                    kanoon_id=cand.key[:100],
                    title=cand.title[:1000],
                    court=(cand.court or "Court not stated")[:300],
                    judges_json=json.dumps(cand.judges[:7]),
                    citation=(cand.citation or "")[:500],
                    decision_date=(cand.date or "")[:30],
                    indian_kanoon_url=cand.url[:500],
                    similarity_score=res.composite,
                    ai_summary=str(summ.get("aiSummary") or (cand.headline[:600] if cand.headline else "")),
                    important_paragraphs_json=json.dumps([
                        {"paragraph_number": pp["paragraph_number"], "text": pp["text"][:1500], "relevance_note": pp.get("relevance_note", "")}
                        for pp in key_paras
                    ]),
                    legal_issues_json=json.dumps([str(x) for x in (summ.get("legalIssues") or [])][:3]),
                    why_it_matches=str(summ.get("whyItMatches") or ""),
                    source=cand.source,
                    similarity_json=json.dumps({"scores": res.scores, "composite": res.composite, "evidence": res.evidence}),
                )
                rows.append((RELEVANCE_RANK.get(str(summ.get("relevance", "")).lower(), 1), res.composite, j))

            # Drop judgments the reviewer marked "low" when enough relevant ones exist; keep the best few.
            relevant = [row for row in rows if row[0] > 0]
            pool = relevant if len(relevant) >= 3 else rows
            pool.sort(key=lambda row: (row[0], row[1]), reverse=True)
            judgments = [row[2] for row in pool[:MAX_JUDGMENTS]]
            for j in judgments:
                db.add(j)

            session.status = cast(Any, "complete")
            session.judgment_count = len(judgments)
            session.error_message = None
            await db.commit()
            logger.info(
                "Research pipeline complete",
                session_id=session_id,
                judgments=len(judgments),
                from_index=sum(1 for j in judgments if j.source == "case_index"),
            )
            return {"status": "complete", "judgmentCount": len(judgments)}

        except Exception as exc:  # noqa: BLE001
            logger.error("Research pipeline crashed", session_id=session_id, error=str(exc), exc_info=True)
            await db.rollback()
            return await fail("An unexpected error occurred while researching. Please retry.")


def _attach_semantic(candidates: list[Candidate], facts: str, issues_text: str) -> None:
    """cos(user facts, FACTS passage) and cos(user issues, RATIO passage) with the index's dense model."""
    from app.services.search.case_index_service import _cosine, case_index_service

    jobs: list[tuple[int, str, str]] = []
    for i, c in enumerate(candidates):
        if c.source != "case_index":
            continue
        for role, dim in (("facts", "factual"), ("ratio", "ratio")):
            pp = next((x for x in c.paragraphs if x.get("role") == role), None)
            if pp:
                jobs.append((i, dim, pp["text"]))
    if not jobs:
        return
    try:
        vecs = case_index_service.embed_dense([facts[:2000], (issues_text or facts)[:2000]] + [t for _, _, t in jobs])
    except Exception as exc:  # noqa: BLE001
        logger.warning("Dense embedding failed; lexical scoring only", error=str(exc)[:200])
        return
    if not vecs:
        return
    f_vec, i_vec = vecs[0], vecs[1]
    for (i, dim, _), v in zip(jobs, vecs[2:], strict=True):
        sem = candidates[i].semantic or {}
        sem[dim] = _cosine(f_vec if dim == "factual" else i_vec, v)
        candidates[i].semantic = sem
