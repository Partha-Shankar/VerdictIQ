"""
JurisConsult agent — plans, calls tools, answers, then verifies its own citations.

Loop: model ⇄ tools (≤ MAX_STEPS) → draft answer → verification:
every case the answer names must match a source retrieved by a tool (or the bound
matter). If not, the model gets one revision round to verify or remove them;
anything still unverified is flagged in the answer and in `unverifiedCitations`.
"""

from __future__ import annotations

import re
from typing import Any

from app.core.logging import get_logger
from app.services.agent.tools import Evidence, SourceRef, ToolRunner
from app.services.ai import AIRequest, ChatMessage, create_ai_provider

logger = get_logger(__name__)

MAX_STEPS = 5
REVISION_STEPS = 2

SYSTEM_PROMPT = """You are VerdictIQ JurisConsult, a research assistant for Indian law.

How you work:
- For substantive legal questions, use your tools before answering: search_case_law → read_judgment for authorities,
  get_statute / map_section for statutory text and IPC↔BNS, CrPC↔BNSS, IEA↔BSA correspondence.
- Cite ONLY cases you retrieved with tools (or listed in the user's matter). Never invent a case name, citation,
  date, paragraph or quotation. If tools found nothing relevant, say so plainly.
- Quote statutory language only from get_statute results.
- Greetings or questions about yourself: answer briefly without tools.
- Answer in concise markdown: short headings, bullets, **bold case names** (court, date) as returned by the tools.
{context}"""


def _named_cases(answer: str) -> list[str]:
    from app.services.legal_intel_service import extract_case_names

    names: list[str] = []
    # Bold segments often hold a case name, but may be a whole heading around it
    # ("**Holding in *Arnesh Kumar v. State of Bihar***"): take the case name inside, not the heading.
    for seg in re.findall(r"\*\*(.+?)\*\*", answer or ""):
        seg = seg.replace("*", "").strip()
        if not re.search(r"\bv(?:s)?\.?\s", seg, re.IGNORECASE):
            continue
        inner = extract_case_names(seg, limit=3)
        if inner:
            names += inner
        elif len(seg.split()) <= 12:
            names.append(seg)
    names += extract_case_names((answer or "").replace("*", ""), limit=20)
    seen: list[str] = []
    for n in names:
        n = re.split(r"[\[(]", n)[0].strip(" .,*")
        if len(n) > 8 and n not in seen:
            seen.append(n)
    return seen


def _match(name: str, sources: list[SourceRef]) -> SourceRef | None:
    from app.services.legal_intel_service import _title_match

    class _T:  # adapter: _title_match expects objects with `.title`
        def __init__(self, ref: SourceRef) -> None:
            self.title, self.ref = ref.title, ref

    hit = _title_match(name, [_T(s) for s in sources if s.kind == "judgment"])
    return hit.ref if hit is not None else None


_TOOL_MARKUP = re.compile(r"<tool_call>.*?(</tool_call>|$)|<function=.*?(</function>|$)", re.DOTALL | re.IGNORECASE)


def _clean_answer(text: str) -> str:
    """Remove pseudo tool-call markup some models print instead of calling tools, and normalise the
    narrow/no-break spaces some models put inside case names (they leak into the unverified list)."""
    text = re.sub(r"[   ]", " ", text or "")
    return _TOOL_MARKUP.sub("", text).strip()


async def _loop(ai: Any, runner: ToolRunner, messages: list[ChatMessage], steps: int) -> tuple[str, Any]:
    """Run model ⇄ tools until the model answers without tool calls (or the tool budget is spent)."""
    resp = None
    for step in range(steps):
        resp = await ai.generate(
            AIRequest(messages=messages, tools=runner.specs(), temperature=0.15, max_tokens=1800,
                      metadata={"purpose": "jurisconsult_agent"})
        )
        if not resp.tool_calls:
            answer = _clean_answer(resp.content)
            if answer:
                return answer, resp
            break  # model printed tool markup instead of calling tools → force a final answer below
        messages.append(ChatMessage(role="assistant", content=resp.content or None, tool_calls=resp.tool_calls))
        for call in resp.tool_calls[:4]:
            result = await runner.run(call.name, call.parsed_arguments())
            messages.append(ChatMessage(role="tool", tool_call_id=call.id, name=call.name, content=result))
    # Tool budget spent: answer now from what was retrieved.
    for _ in range(2):
        messages.append(ChatMessage(
            role="user",
            content="Tool budget reached. Write the final answer NOW from the tool results above. "
            "Do not call tools or print tool syntax. If the results do not cover something, say so.",
        ))
        resp = await ai.generate(
            AIRequest(messages=messages, temperature=0.15, max_tokens=1800, metadata={"purpose": "jurisconsult_agent"})
        )
        answer = _clean_answer(resp.content)
        if answer:
            return answer, resp
    return "I could not complete this answer. Please rephrase or try again.", resp


async def run_jurisconsult_agent(
    message: str,
    history: list[dict[str, Any]] | None,
    db: Any,
    session: Any = None,
    focus_precedent: dict[str, Any] | str | None = None,
) -> dict[str, Any]:
    from app.services.legal_intel_service import _history_messages, statute_context

    ai = create_ai_provider()
    evidence = Evidence()
    runner = ToolRunner(db=db, session=session, evidence=evidence, question=message)

    context: list[str] = []
    if session is not None:
        context.append(f"\nACTIVE MATTER: {session.title}. Use get_matter for its facts and retrieved precedents.")
        for j in list(session.judgments or [])[:8]:  # matter precedents are citable sources
            evidence.add(SourceRef(title=j.title, court=j.court, date=j.decision_date, url=j.indian_kanoon_url, kanoon_id=j.kanoon_id))
    if isinstance(focus_precedent, dict) and focus_precedent.get("title"):
        fp = focus_precedent
        context.append(f"\nFOCUS PRECEDENT chosen by the user: {fp.get('title')} ({fp.get('court', '')}). Read it with read_judgment if it has an id: {fp.get('id', 'n/a')}.")
        evidence.add(SourceRef(title=str(fp.get("title")), court=str(fp.get("court", ""))))
    # Statutes cited directly in the question are fetched up-front (cheap, deterministic).
    statute_items, statute_block = await statute_context(db, message)
    evidence.statutes.extend(statute_items)
    if statute_block:
        context.append("\n" + statute_block)

    messages = [ChatMessage(role="system", content=SYSTEM_PROMPT.format(context="".join(context)))]
    messages += _history_messages(history, message, limit=6)
    messages.append(ChatMessage(role="user", content=message))

    answer, resp = await _loop(ai, runner, messages, MAX_STEPS)

    # ── Verification pass ─────────────────────────────────────────────── #
    sources = list(evidence.sources.values())
    unverified = [n for n in _named_cases(answer) if _match(n, sources) is None]
    if unverified:
        evidence.trace.append({"tool": "verify", "args": {}, "summary": f"{len(unverified)} unverified case name(s); asking model to verify or remove"})
        messages.append(ChatMessage(role="assistant", content=answer))
        messages.append(ChatMessage(
            role="user",
            content="Verification check: these case names were not retrieved by your tools: "
            + "; ".join(unverified)
            + ". Verify each with search_case_law/read_judgment, or remove it. Then give the corrected final answer only.",
        ))
        answer, resp = await _loop(ai, runner, messages, REVISION_STEPS)
        sources = list(evidence.sources.values())
        unverified = [n for n in _named_cases(answer) if _match(n, sources) is None]
        if unverified:
            answer += "\n\n> ⚠️ **Not verified by VerdictIQ:** " + "; ".join(unverified) + " — check these before relying on them."

    cited: list[dict[str, Any]] = []
    for name in _named_cases(answer):
        ref = _match(name, sources)
        if ref is not None and all(c["title"] != ref.title for c in cited):
            cited.append({"title": ref.title, "court": ref.court, "date": ref.date, "url": ref.url, "kanoonId": ref.kanoon_id, "read": ref.read, "verified": True})

    from app.services.legal_intel_service import LegalIntelligenceService

    return {
        "answer": answer,
        "detectedCases": [c["title"] for c in cited],
        "citations": cited,
        "unverifiedCitations": unverified,
        "statutoryProvisions": evidence.statutes[:6],
        "reportedJudgments": [],
        "suggestedFollowUps": LegalIntelligenceService._followups(message),
        "trace": evidence.trace,
        "modelUsed": getattr(resp, "model", ""),
        "provider": getattr(resp, "provider", ""),
        "groundedIn": [j.title for j in list(getattr(session, "judgments", None) or [])[:6]] if session is not None else [],
    }
