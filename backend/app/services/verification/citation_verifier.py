"""
Citation Verifier — checks a draft, petition or AI answer for:
  • case authorities that cannot be found (possible fabrication),
  • quotations attributed to a judgment that do not appear in its available text,
  • statutory references to provisions that do not exist.

Sources: VerdictIQ's Supreme Court index (Qdrant), then Indian Kanoon search, and the
statute DB. Honest limits are reported (e.g. index holds key passages, not full text, so
an unmatched quote is "not found in available text", not "fabricated").
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from app.core.logging import get_logger
from app.services.legal_intel_service import _norm, _quote_supported, _title_match, extract_case_names
from app.services.scoring.similarity import extract_provisions

logger = get_logger(__name__)

REPORTER_RE = re.compile(
    r"(\(\d{4}\)\s*\d{1,3}\s*SCC\s*\d{1,4}"            # (2014) 8 SCC 273
    r"|\d{4}\s*Supp\s*\(\d\)\s*SCC\s*\d{1,4}"          # 1992 Supp (1) SCC 335
    r"|AIR\s*\d{4}\s*SC\s*\d{1,5}"                      # AIR 1978 SC 597
    r"|\[\d{4}\]\s*\d{1,3}\s*S\.?C\.?R\.?\s*\d{1,5}"    # [2020] 2 S.C.R. 1
    r"|\d{4}\s*INSC\s*\d{1,5}"                          # 2026 INSC 668
    r"|\d{4}\s*SCC\s*OnLine\s*SC\s*\d{1,5})",           # 2021 SCC OnLine SC 315
    re.IGNORECASE,
)
QUOTE_RE = re.compile(r"[\"“]([^\"”]{40,600})[\"”]")


@dataclass
class _Ref:
    title: str
    court: str = ""
    date: str = ""
    citation: str = ""
    url: str = ""
    source: str = ""
    case_id: str = ""


@dataclass
class CaseCheck:
    name: str
    citation_in_text: str = ""
    status: str = "not_found"  # verified | not_found | unchecked
    matched_title: str = ""
    court: str = ""
    date: str = ""
    reporter_citation: str = ""
    source: str = ""
    url: str = ""
    quotes: list[dict[str, Any]] = field(default_factory=list)
    note: str = ""


def _paragraph_of(text: str, needle: str) -> str:
    for para in re.split(r"\n\s*\n", text):
        if needle in para:
            return para
    return text


def _kanoon_title_query(name: str) -> str:
    """Kanoon full-text search for a case name returns the judgments that *cite* it; `title:` finds the case itself."""
    q = re.sub(r"\b(?:v|vs|versus)\b\.?", " ", name, flags=re.IGNORECASE)
    q = re.sub(r"[^\w\s&]", " ", q)
    return "title: " + re.sub(r"\s+", " ", q).strip()


def _prefer_year(refs: list[_Ref], citation: str) -> list[_Ref]:
    """When the text gives a year (e.g. "(2014) 8 SCC 273"), try same-year records first (stable order otherwise)."""
    m = re.search(r"\b(19|20)\d{2}\b", citation or "")
    if not m:
        return refs
    year = m.group(0)
    return sorted(refs, key=lambda r: 0 if year in f"{r.date} {r.title}" else 1)


async def verify_text(text: str, db: Any) -> dict[str, Any]:
    from app.services.search.case_index_service import CaseIndexUnavailable, case_index_service
    from app.services.search.kanoon_service import IndianKanoonService
    from app.services.statutes.statute_service import StatuteService

    text = text or ""
    names = list(dict.fromkeys(
        [n.strip(" .,*") for n in re.findall(r"\*\*(.+?)\*\*", text) if re.search(r"\bv(?:s)?\.?\s", n, re.I)]
        + extract_case_names(text, limit=40)
    ))
    reporter_cites = [m.group(1) for m in REPORTER_RE.finditer(text)]

    kanoon = IndianKanoonService()
    kanoon_ok = True
    checks: list[CaseCheck] = []

    for name in names[:25]:
        para = _paragraph_of(text, name)
        cite_here = next((c for c in reporter_cites if c in para), "")
        check = CaseCheck(name=name, citation_in_text=cite_here)
        candidates: list[_Ref] = []
        if case_index_service.is_configured():
            try:
                for h in await case_index_service.search(name, limit_cases=5):
                    candidates.append(_Ref(h.title, h.court, h.decision_date, h.citation, h.kanoon_search_url, "VerdictIQ SC index", h.case_id))
            except CaseIndexUnavailable:
                pass
        hit = _title_match(name, candidates)  # type: ignore[arg-type]
        if hit is None and kanoon_ok:
            try:
                kanoon_refs = [
                    _Ref(h.title, h.court, h.decision_date, "", h.doc_url, "Indian Kanoon", "")
                    for h in (await kanoon.search(query=_kanoon_title_query(name), pagenum=0))[:8]
                ]
                candidates.extend(_prefer_year(kanoon_refs, cite_here))
                hit = _title_match(name, candidates)  # type: ignore[arg-type]
            except Exception as exc:  # noqa: BLE001
                kanoon_ok = False
                logger.warning("Kanoon unavailable during verification", error=str(exc)[:200])
        if hit is not None:
            check.status = "verified"
            check.matched_title, check.court, check.date = hit.title, hit.court, hit.date
            check.reporter_citation, check.source, check.url = hit.citation, hit.source, hit.url
            if cite_here and hit.citation and _norm(cite_here) != _norm(hit.citation):
                check.note = f"Citation in text ({cite_here}) differs from the reported citation on record ({hit.citation}) — check which is correct."
            # quotations near this case name
            for q in QUOTE_RE.findall(para)[:3]:
                if hit.case_id:
                    passages = await case_index_service.fetch_case_passages(hit.case_id)
                    found = _quote_supported(q, " ".join(p.text for p in passages))
                    check.quotes.append({
                        "quote": q[:300],
                        "status": "found" if found else "not_found_in_available_text",
                        "note": "" if found else "VerdictIQ holds key passages, not the full judgment — confirm this quote against the full text.",
                    })
                else:
                    check.quotes.append({"quote": q[:300], "status": "unchecked", "note": "Full text not available for automatic quote checking."})
        else:
            check.status = "not_found" if kanoon_ok or case_index_service.is_configured() else "unchecked"
            check.note = (
                "Not found in VerdictIQ's Supreme Court index or Indian Kanoon search. It may be a High Court/unreported case, "
                "a misspelling — or a fabricated citation. Verify before filing."
                if check.status == "not_found" else "Case-law search services were unavailable; could not check."
            )
        checks.append(check)

    # statutory references
    svc = StatuteService(db)
    statutes = []
    for pid in sorted(extract_provisions(text))[:40]:
        act, num = pid.split(":", 1)
        prov = await svc.get_provision(act, num)
        statutes.append({
            "reference": pid,
            "status": "valid" if prov is not None else "not_found",
            "heading": prov.heading if prov is not None else "",
            "note": "" if prov is not None else f"No provision {num} found in {act.upper()} in VerdictIQ's statute database — check the section number.",
        })

    summary = {
        "casesChecked": len(checks),
        "casesVerified": sum(c.status == "verified" for c in checks),
        "casesNotFound": sum(c.status == "not_found" for c in checks),
        "quotesNotFound": sum(1 for c in checks for q in c.quotes if q["status"] != "found"),
        "statutesChecked": len(statutes),
        "statutesNotFound": sum(s["status"] == "not_found" for s in statutes),
    }
    return {
        "summary": summary,
        "cases": [c.__dict__ for c in checks],
        "statutes": statutes,
        "reporterCitationsFound": reporter_cites,
        "limitations": [
            "Treatment by later judgments (overruled / distinguished) is not checked automatically.",
            "The VerdictIQ index covers Supreme Court judgments; High Court cases are checked via Indian Kanoon only.",
        ],
    }
