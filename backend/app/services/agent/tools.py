"""
Tools the JurisConsult agent can call. Every tool returns compact JSON-serialisable data
and records what it retrieved in the run's Evidence, which the verifier later uses.
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any

from app.core.logging import get_logger
from app.services.ai import ToolSpec
from app.services.scoring.similarity import tokenize

logger = get_logger(__name__)

MAX_TOOL_CHARS = 2600  # keep tool results small: free-tier LLM token budgets are tight


@dataclass
class SourceRef:
    """A legal source actually retrieved during the run (eligible to be cited)."""

    title: str
    court: str = ""
    date: str = ""
    url: str = ""
    kanoon_id: str = ""
    kind: str = "judgment"  # judgment | statute
    read: bool = False      # full text was read (not just a search hit)


@dataclass
class Evidence:
    sources: dict[str, SourceRef] = field(default_factory=dict)
    statutes: list[dict[str, Any]] = field(default_factory=list)
    trace: list[dict[str, Any]] = field(default_factory=list)

    def add(self, ref: SourceRef) -> None:
        key = ref.kanoon_id or ref.title
        existing = self.sources.get(key)
        if existing is None or (ref.read and not existing.read):
            self.sources[key] = ref


TOOL_SPECS: list[ToolSpec] = [
    ToolSpec(
        name="search_case_law",
        description="Search Indian case law: VerdictIQ's Supreme Court index (semantic + keyword) and Indian Kanoon. "
        "Use a short description of the legal point, e.g. 'anticipatory bail 498A matrimonial dispute'. "
        "Returns titles, courts, dates, citations and ids to pass to read_judgment.",
        parameters={
            "type": "object",
            "properties": {"query": {"type": "string", "description": "Short keyword query"}},
            "required": ["query"],
        },
    ),
    ToolSpec(
        name="read_judgment",
        description="Read the paragraphs of a judgment (by id from search_case_law or the matter) most relevant to a focus "
        "question. Use this before relying on or quoting a judgment.",
        parameters={
            "type": "object",
            "properties": {
                "kanoon_id": {"type": "string"},
                "focus": {"type": "string", "description": "What you want to learn from the judgment"},
            },
            "required": ["kanoon_id"],
        },
    ),
    ToolSpec(
        name="get_statute",
        description="Official text of a provision from VerdictIQ's statute database, with IPC<->BNS / CrPC<->BNSS / "
        "IEA<->BSA correspondence. act examples: constitution, ipc, bns, crpc, bnss, iea, bsa, cpc, ni_act.",
        parameters={
            "type": "object",
            "properties": {"act": {"type": "string"}, "number": {"type": "string", "description": "e.g. 438, 498A, 21"}},
            "required": ["act", "number"],
        },
    ),
    ToolSpec(
        name="map_section",
        description="Map a section between the old and new criminal codes (IPC->BNS, CrPC->BNSS, IEA->BSA, or reverse).",
        parameters={
            "type": "object",
            "properties": {"act": {"type": "string"}, "number": {"type": "string"}},
            "required": ["act", "number"],
        },
    ),
]

MATTER_TOOL = ToolSpec(
    name="get_matter",
    description="Facts, extracted issues and retrieved precedents (with ids) of the user's active research matter.",
    parameters={"type": "object", "properties": {}},
)


def _clip(data: Any) -> str:
    text = json.dumps(data, ensure_ascii=False)
    return text if len(text) <= MAX_TOOL_CHARS else text[: MAX_TOOL_CHARS - 20] + '…"]}'


class ToolRunner:
    """Executes tool calls against real services and records evidence."""

    def __init__(self, db: Any, session: Any, evidence: Evidence, question: str) -> None:
        from app.services.search.kanoon_service import IndianKanoonService

        self.db = db
        self.session = session
        self.evidence = evidence
        self.question = question
        self.kanoon = IndianKanoonService()
        self._failures: dict[str, int] = {}
        self._calls: dict[str, int] = {}

    def specs(self) -> list[ToolSpec]:
        return TOOL_SPECS + ([MATTER_TOOL] if self.session is not None else [])

    async def run(self, name: str, args: dict[str, Any]) -> str:
        handler = getattr(self, f"_t_{name}", None)
        self._calls[name] = self._calls.get(name, 0) + 1
        if handler is None:
            result: Any = {"error": f"unknown tool {name}"}
        elif name == "search_case_law" and self._calls.get(name, 0) > 3:
            result = {"error": "Search limit reached for this question. Read the most relevant results with "
                               "read_judgment, or write the answer from the results you already have."}
        elif self._failures.get(name, 0) >= 2:
            # Circuit breaker: don't burn time on a dead external service.
            result = {"error": f"{name} is unavailable right now (external service not responding). "
                               "Do not call it again; tell the user plainly what could not be retrieved."}
        else:
            try:
                result = await handler(**{k: v for k, v in args.items() if isinstance(k, str)})
                self._failures[name] = 0
            except TypeError as exc:
                result = {"error": f"bad arguments: {exc}"}
            except Exception as exc:  # noqa: BLE001 — tool failures are reported to the model, not raised
                self._failures[name] = self._failures.get(name, 0) + 1
                logger.warning("Agent tool failed", tool=name, error=str(exc)[:200])
                result = {"error": f"{name} failed: {type(exc).__name__}"}
        summary = result.get("summary") if isinstance(result, dict) else None
        self.evidence.trace.append({"tool": name, "args": args, "summary": summary or ("error" if isinstance(result, dict) and "error" in result else "ok")})
        return _clip(result)

    # ── tools ─────────────────────────────────────────────────────────── #
    async def _t_search_case_law(self, query: str, **_: Any) -> dict[str, Any]:
        """VerdictIQ's own Supreme Court index first (fast, has FACTS/RATIO passages), Indian Kanoon second."""
        from app.services.search.case_index_service import CaseIndexUnavailable, case_index_service

        results: list[dict[str, Any]] = []
        notes: list[str] = []
        if case_index_service.is_configured():
            try:
                for h in await case_index_service.search(query, limit_cases=5):
                    self.evidence.add(SourceRef(title=h.title, court=h.court, date=h.decision_date, url=h.kanoon_search_url, kanoon_id=f"sc:{h.case_id}"))
                    ratio = h.passage("ratio") or h.passage("ruling") or (h.passages[0] if h.passages else None)
                    results.append({"id": f"sc:{h.case_id}", "title": h.title, "court": h.court, "date": h.decision_date,
                                    "citation": h.citation, "holding_snippet": (ratio.text[:240] if ratio else "")})
            except CaseIndexUnavailable:
                notes.append("VerdictIQ index unavailable")

        # A named case ("Arnesh Kumar v. State of Bihar") that the index didn't return: Kanoon's full-text
        # search would list judgments *citing* it, so look the case itself up by title first.
        from types import SimpleNamespace

        from app.services.legal_intel_service import _title_match, extract_case_names
        from app.services.verification.citation_verifier import _kanoon_title_query

        kanoon_queries: list[str] = []
        for name in extract_case_names(query, limit=2):
            if _title_match(name, [SimpleNamespace(title=r["title"]) for r in results]) is None:  # type: ignore[list-item]
                kanoon_queries.append(_kanoon_title_query(name))
        if len(results) < 5:
            kanoon_queries.append(query)
        seen = {r["id"] for r in results}
        for kq in kanoon_queries:
            try:
                # Precedents only (Supreme Court + High Courts): no bare statute pages or tribunal orders.
                for h in (await self.kanoon.search(query=kq, pagenum=0, doctypes="supremecourt,highcourts"))[:4]:
                    if h.kanoon_id in seen:
                        continue
                    seen.add(h.kanoon_id)
                    self.evidence.add(SourceRef(title=h.title, court=h.court, date=h.decision_date, url=h.doc_url, kanoon_id=h.kanoon_id))
                    results.append({"id": h.kanoon_id, "title": h.title, "court": h.court, "date": h.decision_date, "snippet": h.headline[:220]})
            except Exception as exc:  # noqa: BLE001
                notes.append(f"Indian Kanoon unavailable ({type(exc).__name__})")
                if not results:
                    raise
                break
        return {"summary": f"{len(results)} results for '{query}'" + (f" ({'; '.join(notes)})" if notes else ""), "results": results}

    async def _t_read_judgment(self, kanoon_id: str, focus: str = "", **_: Any) -> dict[str, Any]:
        if str(kanoon_id).startswith("sc:"):
            from app.services.search.case_index_service import case_index_service

            passages = await case_index_service.fetch_case_passages(str(kanoon_id)[3:])
            if not passages:
                return {"summary": f"{kanoon_id} not found", "error": "not found"}
            known = self.evidence.sources.get(str(kanoon_id))
            if known is not None:
                known.read = True
            return {
                "summary": f"read {known.title[:60] if known else kanoon_id}",
                "title": known.title if known else "",
                "court": known.court if known else "Supreme Court of India",
                "date": known.date if known else "",
                "passages": [{"role": ps.chunk_type, "text": ps.text[:550]} for ps in passages[:6]],
            }
        doc = await self.kanoon.fetch_document(str(kanoon_id))
        terms = set(tokenize(f"{focus} {self.question}"))
        paras = sorted(doc.paragraphs, key=lambda p: len(terms & set(tokenize(p.text))), reverse=True)[:4]
        paras.sort(key=lambda p: p.paragraph_number)
        self.evidence.add(SourceRef(title=doc.title, court=doc.court, date=doc.decision_date, url=doc.indian_kanoon_url, kanoon_id=doc.kanoon_id, read=True))
        return {
            "summary": f"read {doc.title[:60]}",
            "title": doc.title,
            "court": doc.court,
            "date": doc.decision_date,
            "paragraphs": [{"para": p.paragraph_number, "text": p.text[:550]} for p in paras],
        }

    async def _t_get_statute(self, act: str, number: str, **_: Any) -> dict[str, Any]:
        from app.services.statutes.statute_service import StatuteService

        item = await StatuteService(self.db).get_provision(act, str(number))
        if item is None:
            return {"summary": f"{act} {number} not found", "found": False}
        data = item.model_dump()
        self.evidence.statutes.append(data)
        self.evidence.add(SourceRef(title=f"{data.get('act_title')} {data.get('number')}", kind="statute", read=True))
        return {
            "summary": f"{act} {number}: {data.get('heading', '')[:60]}",
            "act": data.get("act_title"),
            "number": data.get("number"),
            "heading": data.get("heading"),
            "text": (data.get("text") or "")[:1600],
            "corresponds_to": [
                {"act": m.get("to_act"), "number": m.get("to_number"), "verified": m.get("verified")}
                for m in data.get("mappings") or []
                if m.get("to_act") != data.get("act_id")
            ],
        }

    async def _t_map_section(self, act: str, number: str, **_: Any) -> dict[str, Any]:
        from app.services.statutes.statute_service import StatuteService

        mapping = await StatuteService(self.db).map_section(act, str(number)) or {"to": []}
        targets = ", ".join(f"{t.get('act', '')} {t.get('number', '')}" for t in mapping.get("to") or [])
        return {"summary": f"{act} {number} -> {targets or 'no mapping'}", **mapping}

    async def _t_get_matter(self, **_: Any) -> dict[str, Any]:
        s = self.session
        if s is None:
            return {"error": "no active matter"}
        try:
            analysis = json.loads(s.ai_analysis_json or "{}")
        except ValueError:
            analysis = {}
        precedents = []
        for j in list(s.judgments or [])[:6]:
            self.evidence.add(SourceRef(title=j.title, court=j.court, date=j.decision_date, url=j.indian_kanoon_url, kanoon_id=j.kanoon_id))
            precedents.append({"id": j.kanoon_id, "title": j.title, "court": j.court, "date": j.decision_date, "summary": (j.ai_summary or "")[:240]})
        return {
            "summary": f"matter with {len(precedents)} precedents",
            "facts": (s.case_facts or "")[:1200],
            "issues": analysis.get("legalIssues", []),
            "sections": analysis.get("relevantSections", []),
            "precedents": precedents,
        }
