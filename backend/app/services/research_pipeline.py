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
    "searching": (55, "Searching Indian Kanoon..."),
    "retrieving": (68, "Retrieving judgments..."),
    "ranking": (80, "Measuring similarity to your facts..."),
    "summarizing": (92, "Summarising the most relevant judgments..."),
    "complete": (100, "Research complete"),
    "error": (100, "Research failed"),
}
TERMINAL = {"complete", "error"}
MAX_CANDIDATES = 20
MAX_JUDGMENTS = 5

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


async def run_research_pipeline(session_id: str) -> dict[str, Any]:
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

            # ── Querying ────────────────────────────────────────────── #
            await stage("querying")
            queries = [str(q).strip() for q in (analysis.get("searchQueries") or []) if str(q).strip()][:3]
            if not queries:
                kw = [str(k) for k in (analysis.get("keywords") or [])][:4]
                if kw:
                    queries = [" ".join(kw)]
            if not queries:
                return await fail("Could not formulate a search query from the facts.")

            # ── Searching ───────────────────────────────────────────── #
            await stage("searching")
            candidates: dict[str, Any] = {}
            search_errors = 0
            for q in queries:
                try:
                    for item in await kanoon.search(query=q, pagenum=0):
                        candidates.setdefault(item.kanoon_id, item)
                except Exception as exc:  # noqa: BLE001
                    search_errors += 1
                    logger.warning("Kanoon search failed", query=q, error=str(exc)[:200])
                if len(candidates) >= MAX_CANDIDATES:
                    break
            if not candidates:
                if search_errors == len(queries):
                    return await fail("The case-law search service could not be reached. Please retry shortly.")
                session.status = cast(Any, "complete")
                session.judgment_count = 0
                session.error_message = "No judgments matched the generated queries."
                await db.commit()
                return {"status": "complete", "judgmentCount": 0}

            # Pre-rank candidates on title + headline (cheap, measured) before fetching full documents.
            issues_text = " ".join(str(x) for x in (analysis.get("legalIssues") or []) + (analysis.get("keywords") or []))
            sections = [str(x) for x in (analysis.get("relevantSections") or []) + (analysis.get("relevantActs") or [])]
            cand_list = list(candidates.values())[:MAX_CANDIDATES]
            pre = score_precedents(
                facts, issues_text, sections,
                [PrecedentText(id=c.kanoon_id, title=c.title, body=f"{c.title} {c.headline}", holding=c.headline, court=c.court) for c in cand_list],
            )
            ranked = sorted(zip(cand_list, pre, strict=True), key=lambda x: (x[1].composite, "supreme court" in x[0].court.lower(), x[0].num_cited_by), reverse=True)
            chosen = [c for c, _ in ranked[:FETCH_COUNT]]

            # ── Retrieving ──────────────────────────────────────────── #
            await stage("retrieving")
            sem = asyncio.Semaphore(2)  # free-tier LLM/Kanoon limits: keep bursts small

            async def fetch(c: Any) -> tuple[Any, Any]:
                async with sem:
                    try:
                        return c, await kanoon.fetch_document(c.kanoon_id)
                    except Exception as exc:  # noqa: BLE001
                        logger.warning("Kanoon document fetch failed", kanoon_id=c.kanoon_id, error=str(exc)[:200])
                        return c, None

            fetched = await asyncio.gather(*(fetch(c) for c in chosen))

            # ── Ranking: pick the most fact-relevant paragraphs per judgment ── #
            await stage("ranking")
            fact_terms = set(tokenize(facts + " " + issues_text))
            prepared: list[dict[str, Any]] = []
            for cand, doc in fetched:
                paras = [p.model_dump() for p in (doc.paragraphs if doc else [])]
                scored_paras = sorted(paras, key=lambda p: len(fact_terms & set(tokenize(p["text"]))), reverse=True)
                prepared.append({
                    "cand": cand,
                    "doc": doc,
                    "paras": paras,
                    "top_paras": sorted(scored_paras[:3], key=lambda p: p["paragraph_number"]),
                })

            # ── Summarizing ─────────────────────────────────────────── #
            await stage("summarizing")

            async def summarise(item: dict[str, Any]) -> dict[str, Any]:
                cand, doc, paras = item["cand"], item["doc"], item["paras"]
                if not paras:
                    return {}
                excerpt_paras = paras[:4] + [p for p in item["top_paras"] if p not in paras[:4]] + paras[-3:]
                excerpt = "\n".join(f"[{p['paragraph_number']}] {p['text'][:600]}" for p in excerpt_paras)[:4500]
                async with sem:
                    try:
                        return await ai.generate_json(
                            AIRequest(
                                prompt=SUMMARY_PROMPT.format(
                                    facts=facts[:1200], title=cand.title,
                                    court=(doc.court if doc else cand.court) or "court n/a",
                                    date=(doc.decision_date if doc else cand.decision_date) or "date n/a",
                                    paras=excerpt,
                                ),
                                system_prompt="You summarise Indian judgments faithfully. Output valid JSON only.",
                                temperature=0.1,
                                max_tokens=700,
                                metadata={"purpose": "judgment_summary"},
                            )
                        )
                    except Exception as exc:  # noqa: BLE001
                        logger.warning("Judgment summary failed", kanoon_id=cand.kanoon_id, error=str(exc)[:200])
                        return {}

            summaries = await asyncio.gather(*(summarise(it) for it in prepared))

            judgments: list[Judgment] = []
            for item, summ in zip(prepared, summaries, strict=True):
                cand, doc, paras = item["cand"], item["doc"], item["paras"]
                by_no = {p["paragraph_number"]: p for p in paras}
                key_nos = [n for n in (summ.get("keyParagraphs") or []) if isinstance(n, int) and n in by_no][:3]
                key_paras = [by_no[n] for n in key_nos] or item["top_paras"]
                judgments.append(
                    Judgment(
                        session_id=session.id,
                        kanoon_id=cand.kanoon_id,
                        title=(doc.title if doc else cand.title)[:1000],
                        court=((doc.court if doc else "") or cand.court or "Court not stated")[:300],
                        judges_json=json.dumps(doc.judges if doc else ([cand.bench] if cand.bench else [])),
                        citation=(doc.citation if doc else "")[:500],
                        decision_date=((doc.decision_date if doc else "") or cand.decision_date)[:30],
                        indian_kanoon_url=cand.doc_url,
                        similarity_score=0.0,
                        ai_summary=str(summ.get("aiSummary") or (cand.headline[:600] if cand.headline else "")),
                        important_paragraphs_json=json.dumps(
                            [{"paragraph_number": p["paragraph_number"], "text": p["text"][:1500]} for p in key_paras]
                        ),
                        legal_issues_json=json.dumps([str(x) for x in (summ.get("legalIssues") or [])][:3]),
                        why_it_matches=str(summ.get("whyItMatches") or ""),
                    )
                )

            # Measured similarity on exactly the text we store (same method as the heatmap).
            from app.services.legal_intel_service import precedent_text

            scored = score_precedents(facts, issues_text, sections, [precedent_text(j) for j in judgments])
            rows = []
            for j, r, summ in zip(judgments, scored, summaries, strict=True):
                j.similarity_score = r.composite
                rows.append((RELEVANCE_RANK.get(str(summ.get("relevance", "")).lower(), 1), r.composite, j))
            # Drop judgments the reviewer marked "low" when enough relevant ones exist; then keep the best few.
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
            logger.info("Research pipeline complete", session_id=session_id, judgments=len(judgments))
            return {"status": "complete", "judgmentCount": len(judgments)}

        except Exception as exc:  # noqa: BLE001
            logger.error("Research pipeline crashed", session_id=session_id, error=str(exc), exc_info=True)
            await db.rollback()
            return await fail("An unexpected error occurred while researching. Please retry.")
