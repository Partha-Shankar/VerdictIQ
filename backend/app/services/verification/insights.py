"""
Research insights for one matter:
  • citation network — which authorities the retrieved precedents themselves rely on,
  • adverse precedents — similar cases where comparable relief was refused, with grounds to distinguish,
  • comparison — side-by-side view of 2–3 retrieved precedents.
Everything is grounded in stored/retrieved text; LLM judgements are labelled as such.
"""

from __future__ import annotations

import json
import re
from collections import Counter
from typing import Any

from app.core.logging import get_logger
from app.models.session import Judgment, ResearchSession
from app.services.ai import AIRequest, create_ai_provider
from app.services.legal_intel_service import _loads, _norm, precedent_text, session_issue_context

logger = get_logger(__name__)


def _clean_cited(raw: str) -> str:
    """Normalise a raw 'precedents_cited' string to a readable authority label."""
    s = re.sub(r"\s+", " ", raw or "").strip(" .,;:")
    return s[:160]


async def citation_network(session: ResearchSession) -> dict[str, Any]:
    from app.services.search.case_index_service import CaseIndexUnavailable, fetch_case_meta

    judgments = list(session.judgments or [])
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    authority_counter: Counter[str] = Counter()
    authority_label: dict[str, str] = {}
    unavailable = False

    for j in judgments:
        nodes.append({"id": j.id, "label": j.title, "kind": "retrieved", "court": j.court, "date": j.decision_date})
        cited: list[str] = []
        if j.kanoon_id.startswith("sc:") and not unavailable:
            try:
                meta = await fetch_case_meta(j.kanoon_id[3:])
                cited = [_clean_cited(c) for c in (meta or {}).get("precedents_cited") or [] if c]
            except CaseIndexUnavailable:
                unavailable = True
        for c in dict.fromkeys(cited):
            key = _norm(re.split(r"[\[(]", c)[0])[:80]
            if not key:
                continue
            authority_counter[key] += 1
            authority_label.setdefault(key, c)
            edges.append({"from": j.id, "to": f"auth:{key}"})

    # also link retrieved judgments that cite each other
    by_title = {_norm(re.split(r"\bversus\b|\bvs?\b", j.title, flags=re.I)[0])[:40]: j.id for j in judgments}
    for key, count in authority_counter.items():
        node_id = f"auth:{key}"
        target = next((jid for t, jid in by_title.items() if t and t in key), None)
        if target:
            for e in edges:
                if e["to"] == node_id:
                    e["to"] = target
            continue
        nodes.append({"id": node_id, "label": authority_label[key], "kind": "cited", "citedBy": count})

    common = [
        {"authority": authority_label[k], "citedBy": n}
        for k, n in authority_counter.most_common(10) if n >= 2
    ]
    return {
        "nodes": nodes,
        "edges": edges,
        "commonAuthorities": common,
        "note": (
            "Edges come from the authorities each retrieved Supreme Court judgment cites (extracted from its text). "
            "Kanoon-sourced judgments have no citation data here."
            + (" The case index was unavailable for some lookups." if unavailable else "")
        ),
    }


ADVERSE_PROMPT = """User's matter (seeking: {relief}):
{facts}

Candidate precedent: {title} ({court}, {date}) — outcome recorded: {disposal}
Passages:
{passages}

Using ONLY these passages, return JSON:
againstRelief (true if the court refused/denied relief comparable to what the user seeks, or ruled against a party in the user's position; false otherwise),
outcome (one sentence),
howToDistinguish (list of 1-3 concrete factual or legal differences between this precedent and the user's matter, from the passages and facts; empty if none),
confidence ("high" | "medium" | "low").
Do not invent facts that are not in the passages or the user's matter."""


async def adverse_precedents(session: ResearchSession) -> dict[str, Any]:
    from app.services.search.case_index_service import CaseIndexUnavailable, case_index_service

    analysis = _loads(session.ai_analysis_json, {})
    relief = str(analysis.get("reliefSought") or analysis.get("caseType") or "the relief sought")
    issues, _ = session_issue_context(session)
    facts = (session.case_facts or "")[:1500]
    if not case_index_service.is_configured():
        return {"items": [], "note": "The case index is not configured, so adverse precedents cannot be searched."}
    try:
        hits = await case_index_service.search(f"{facts} {issues} relief refused rejected dismissed", limit_cases=8)
    except CaseIndexUnavailable:
        return {"items": [], "note": "The case index is unavailable right now. Please retry."}

    session_titles = {_norm(j.title) for j in session.judgments or []}
    ai = create_ai_provider()
    items: list[dict[str, Any]] = []
    for h in hits:
        if _norm(h.title) in session_titles and h.disposal not in ("dismissed",):
            continue
        passages = "\n".join(f"[{p.chunk_type}] {p.text[:600]}" for p in h.passages)[:3500]
        try:
            verdict = await ai.generate_json(AIRequest(
                prompt=ADVERSE_PROMPT.format(relief=relief, facts=facts, title=h.title, court=h.court, date=h.decision_date,
                                             disposal=h.disposal, passages=passages),
                system_prompt="You are a careful Indian litigation analyst. Output valid JSON only.",
                temperature=0.1, max_tokens=600, metadata={"purpose": "adverse_precedent"},
            ))
        except Exception as exc:  # noqa: BLE001
            logger.warning("Adverse precedent analysis failed", case=h.case_id, error=str(exc)[:200])
            continue
        if verdict.get("againstRelief") is True:
            items.append({
                "title": h.title, "court": h.court, "date": h.decision_date, "citation": h.citation,
                "url": h.kanoon_search_url, "disposal": h.disposal,
                "outcome": verdict.get("outcome", ""), "howToDistinguish": verdict.get("howToDistinguish") or [],
                "confidence": verdict.get("confidence", "low"),
            })
        if len(items) >= 5:
            break
    return {
        "items": items,
        "note": "Adverse status and distinguishing points are an AI reading of the retrieved passages — verify against the full judgment.",
    }


COMPARE_PROMPT = """User's matter:
{facts}

Precedents (stored passages):
{cases}

Return JSON:
commonGround (1-2 sentences: what these precedents share in relation to the user's matter),
differences (list of {{aspect, notes}} where notes maps each precedent id to a short description; aspects such as facts, provision, procedural stage, outcome, ratio),
strongest ({{id, reason}}: the precedent most useful to the user's matter and why, or id "" if none is clearly better).
Use only the passages given; write "not stated" when the passages do not say."""


async def compare_judgments(session: ResearchSession, judgment_ids: list[str]) -> dict[str, Any]:
    chosen: list[Judgment] = [j for j in session.judgments or [] if j.id in judgment_ids][:3]
    if len(chosen) < 2:
        return {"error": "Select 2 or 3 judgments from this matter to compare."}
    cases_block = []
    columns = []
    for j in chosen:
        pt = precedent_text(j)
        sim = _loads(getattr(j, "similarity_json", None), {}) or {}
        columns.append({
            "id": j.id, "title": j.title, "court": j.court, "date": j.decision_date, "citation": j.citation,
            "source": getattr(j, "source", "kanoon"), "scores": sim.get("scores"), "composite": j.similarity_score,
            "summary": j.ai_summary, "keyPassages": _loads(j.important_paragraphs_json, [])[:3],
        })
        cases_block.append(json.dumps({"id": j.id, "title": j.title, "text": (pt.body + " " + pt.holding)[:1600]}, ensure_ascii=False))
    resp = await create_ai_provider().generate_json(AIRequest(
        prompt=COMPARE_PROMPT.format(facts=(session.case_facts or "")[:1200], cases="\n".join(cases_block)),
        system_prompt="You compare Indian judgments precisely. Output valid JSON only.",
        temperature=0.1, max_tokens=1200, metadata={"purpose": "compare_judgments"},
    ))
    return {"columns": columns, "analysis": resp, "note": "The comparison text is an AI reading of the stored passages; scores are measured."}
