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


_VERSUS = re.compile(r"\s(?:v\.|vs\.?|versus)\s", re.I)
# Words allowed inside a party name even though they are lower-case ("State of Bihar", "Jain and Another").
_NAME_CONNECTORS = {"of", "and", "&", "the", "for", "de", "da", "del", "bin", "alias", "@"}
# Lead-in words the extractor sometimes glues to the front of a case name ("In Hema Mishra v. …").
_LEAD_IN = {"in", "see", "also", "cited", "case", "cases", "law", "laws", "judgment", "judgments", "ref", "reference", "relied", "on", "upon", "per", "vide", "cf."}


def _clean_cited(raw: str) -> str:
    """Normalise a raw 'precedents_cited' string to a readable authority label.

    The extractor sometimes keeps the sentence the name sat in ("Apex Court in the case of P. Chidambaram v. …",
    "Court in Balchand Jain v. …"). Keep only the party names around "v." plus the citation that follows, so the same
    authority cited by two precedents is recognised as one.
    """
    s = re.sub(r"\s+", " ", raw or "").strip(" .,;:")
    s = re.sub(r"\b(of|in)([A-Z]\.)", r"\1 \2", s)  # "ofP. Chidambaram" → "of P. Chidambaram"
    m = _VERSUS.search(s)
    if m:
        words = s[: m.start()].split(" ")
        keep: list[str] = []
        for w in reversed(words):
            bare = w.strip("(),;:")
            if not bare:
                break
            if bare[0].isupper() or bare.lower() in _NAME_CONNECTORS or re.fullmatch(r"[A-Z]\.?", bare):
                keep.append(w)
                continue
            break
        keep.reverse()
        while keep and (keep[0].lower().strip(".,") in _LEAD_IN or keep[0].lower() in _NAME_CONNECTORS):
            keep.pop(0)
        if keep:
            s = " ".join(keep) + s[m.start():]
    return s.strip(" .,;:")[:160]


_REPORTERS = (
    (re.compile(r"\((\d{4})\)\s*(\d+)\s*SCC\s*(\d+)", re.I), "scc"),
    (re.compile(r"\[(\d{4})\]\s*(\d+)\s*S\.?\s?C\.?\s?R\.?\s*(\d+)", re.I), "scr"),
    (re.compile(r"AIR\s*(\d{4})\s*SC\s*(\d+)", re.I), "air"),
)


def _authority_key(label: str) -> tuple[str, str]:
    """(key, name_key) for an authority. A reporter citation, when present, identifies the case even when the
    party names are spelt differently ("Gur Baksh Singh" / "Gurbaksh Singh Sibbia", both (1980) 2 SCC 565)."""
    name_key = _norm(re.split(r"[\[(]", label)[0])[:80]
    for rx, tag in _REPORTERS:
        m = rx.search(label)
        if m:
            return f"{tag} {' '.join(m.groups())}", name_key
    return name_key, name_key


async def citation_network(session: ResearchSession) -> dict[str, Any]:
    from app.services.search.case_index_service import CaseIndexUnavailable, fetch_case_meta

    judgments = list(session.judgments or [])
    nodes: list[dict[str, Any]] = []
    edges: list[dict[str, Any]] = []
    authority_counter: Counter[str] = Counter()
    authority_label: dict[str, str] = {}
    authority_name: dict[str, str] = {}
    unavailable = False

    with_data = 0
    for j in judgments:
        node = {"id": j.id, "label": j.title, "kind": "retrieved", "court": j.court, "date": j.decision_date,
                "citation": j.citation, "hasCitationData": False}
        nodes.append(node)
        cited: list[str] = []
        if j.kanoon_id.startswith("sc:") and not unavailable:
            try:
                meta = await fetch_case_meta(j.kanoon_id[3:])
                cited = [_clean_cited(c) for c in (meta or {}).get("precedents_cited") or [] if c]
            except CaseIndexUnavailable:
                unavailable = True
        if cited:
            node["hasCitationData"] = True
            with_data += 1
        seen_keys: set[str] = set()
        for c in dict.fromkeys(cited):
            key, name_key = _authority_key(c)
            if not key or key in seen_keys:
                continue
            seen_keys.add(key)
            authority_counter[key] += 1
            authority_label.setdefault(key, c)
            authority_name.setdefault(key, name_key)
            edges.append({"from": j.id, "to": f"auth:{key}"})

    # also link retrieved judgments that cite each other
    by_title = {_norm(re.split(r"\bversus\b|\bvs?\b", j.title, flags=re.I)[0])[:40]: j.id for j in judgments}
    for key, count in authority_counter.items():
        node_id = f"auth:{key}"
        target = next((jid for t, jid in by_title.items() if t and t in authority_name.get(key, key)), None)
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
        "coverage": {"withCitationData": with_data, "total": len(judgments)},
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
    # The same measured scores (0–100) the Similarity tab shows, so the two views always agree.
    from app.services.legal_intel_service import legal_intel_service

    matrix = {r["judgmentId"]: r for r in legal_intel_service.compute_similarity_matrix(session)["matrix"]}
    for j in chosen:
        pt = precedent_text(j)
        row = matrix.get(j.id, {})
        columns.append({
            "id": j.id, "title": j.title, "court": j.court, "date": j.decision_date, "citation": j.citation,
            "source": getattr(j, "source", "kanoon"), "scores": row.get("scores"), "composite": row.get("compositeScore", j.similarity_score),
            "method": (row.get("evidence") or {}).get("method"), "sharedProvisions": (row.get("evidence") or {}).get("sharedProvisions", []),
            "summary": j.ai_summary, "keyPassages": _loads(j.important_paragraphs_json, [])[:3],
        })
        cases_block.append(json.dumps({"id": j.id, "title": j.title, "text": (pt.body + " " + pt.holding)[:1600]}, ensure_ascii=False))
    resp = await create_ai_provider().generate_json(AIRequest(
        prompt=COMPARE_PROMPT.format(facts=(session.case_facts or "")[:1200], cases="\n".join(cases_block)),
        system_prompt="You compare Indian judgments precisely. Output valid JSON only.",
        temperature=0.1, max_tokens=1200, metadata={"purpose": "compare_judgments"},
    ))
    return {"columns": columns, "analysis": resp, "note": "The comparison text is an AI reading of the stored passages; scores are measured."}
