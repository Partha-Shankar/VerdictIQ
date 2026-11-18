"""
Legal Intelligence Service — VerdictIQ (v3, Phase 0).

1. Court-ready written submissions (memo) — LLM-drafted, then every cited precedent and
   quoted holding is checked against the session's retrieved judgments.
2. Explainable 5-D similarity matrix — measured from text (see services/scoring).
3. Grounded chat over the session's retrieved precedents.
4. JurisConsult conversational assistant (global or session-bound).

Golden rule: no fabricated legal content. If no LLM is reachable, AIUnavailableError
propagates and the API answers HTTP 503 with an honest message.
"""

from __future__ import annotations

import json
import re
from typing import Any

from app.core.logging import get_logger
from app.models.session import Judgment, ResearchSession
from app.services.ai import AIRequest, ChatMessage, create_ai_provider
from app.services.scoring import WEIGHTS, PrecedentText, score_precedents
from app.services.scoring.similarity import extract_provisions, tokenize

logger = get_logger(__name__)

_CASE_NAME = re.compile(
    r"\b([A-Z][A-Za-z.&'\-]+(?:\s+[A-Z][A-Za-z.&'\-]+){0,6}\s+v(?:s)?\.?\s+(?:The\s+)?[A-Z][A-Za-z.&'\-]+(?:\s+(?:of\s+)?[A-Z][A-Za-z.&'\-]+){0,6})"
)


# ── helpers ──────────────────────────────────────────────────────────────── #
def _loads(raw: str | None, default: Any) -> Any:
    try:
        return json.loads(raw) if raw else default
    except (TypeError, ValueError):
        return default


def precedent_text(j: Judgment) -> PrecedentText:
    """Collect the text we actually hold for a judgment."""
    paras = _loads(j.important_paragraphs_json, [])
    para_text = " ".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in paras)
    issues = " ".join(str(x) for x in _loads(j.legal_issues_json, []))
    return PrecedentText(
        id=j.id,
        title=j.title or "",
        body=f"{j.ai_summary or ''} {para_text}".strip(),
        holding=f"{j.why_it_matches or ''} {j.ai_summary or ''} {issues}".strip(),
        court=j.court or "",
    )


def session_issue_context(session: ResearchSession) -> tuple[str, list[str]]:
    """(issues text, sections list) from the session's stored AI analysis."""
    analysis = _loads(session.ai_analysis_json, {})
    issues = " ".join(str(x) for x in analysis.get("legalIssues", []) + analysis.get("keywords", []))
    sections = [str(x) for x in analysis.get("relevantSections", []) + analysis.get("relevantActs", [])]
    return issues, sections


def _history_messages(history: list[dict[str, Any]] | None, current: str, limit: int) -> list[ChatMessage]:
    """Convert UI history to chat messages; drop a trailing copy of the current message."""
    turns = [
        t for t in (history or [])
        if isinstance(t, dict) and t.get("role") in ("user", "assistant") and isinstance(t.get("content"), str) and t["content"].strip()
    ]
    if turns and turns[-1]["role"] == "user" and turns[-1]["content"].strip() == current.strip():
        turns = turns[:-1]
    return [ChatMessage(role=t["role"], content=t["content"]) for t in turns[-limit:]]


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", (text or "").lower())).strip()


def _party_tokens(title: str) -> set[str]:
    return set(tokenize(re.split(r"\bon\s+\d", title or "")[0]))


def _title_match(name: str, judgments: list[Judgment]) -> Judgment | None:
    """
    Match a cited case name to a retrieved judgment. Kanoon titles carry aliases
    ("A @ B @ C ... vs State"), so we use containment: most of the cited name's
    tokens must appear in the stored title, including its first party token.
    """
    a = set(tokenize(name))
    if len(a) < 2:
        return None
    first = next(iter(tokenize(name)), "")
    best, best_score = None, 0.0
    for j in judgments:
        b = _party_tokens(j.title or "")
        if not b or first not in b:
            continue
        score = len(a & b) / len(a)
        if score > best_score:
            best, best_score = j, score
    return best if best_score >= 0.75 else None


def cited_judgments(answer: str, judgments: list[Judgment]) -> list[Judgment]:
    """Judgments the answer actually names (bold spans and 'X v(s). Y' patterns)."""
    candidates = re.findall(r"\*\*(.+?)\*\*", answer or "") + extract_case_names(answer, limit=20)
    found: list[Judgment] = []
    for cand in candidates:
        j = _title_match(re.split(r"[\[(]", cand)[0], judgments)
        if j is not None and j not in found:
            found.append(j)
    return found


def _quote_supported(quote: str, source: str) -> bool:
    """True if the quote (normalized) appears in the source, or ≥85% of its tokens do in order-insensitive form."""
    q, s = _norm(quote), _norm(source)
    if not q:
        return True
    if q in s:
        return True
    qt = q.split()
    st = set(s.split())
    return len(qt) >= 5 and sum(t in st for t in qt) / len(qt) >= 0.85


def extract_case_names(text: str, limit: int = 8) -> list[str]:
    seen: list[str] = []
    for m in _CASE_NAME.finditer(text or ""):
        name = m.group(1).strip(" .")
        if len(name) > 8 and name not in seen:
            seen.append(name)
        if len(seen) >= limit:
            break
    return seen


async def statute_context(db: Any, text: str, limit: int = 4) -> tuple[list[dict[str, Any]], str]:
    """
    Provisions cited in `text` (e.g. "Section 438 CrPC", "Article 21"), fetched from the
    VerdictIQ statute DB with their code-transition mappings. Returns (UI cards, prompt block).
    """
    if db is None:
        return [], ""
    from app.services.statutes.statute_service import StatuteService

    svc = StatuteService(db)
    items: list[dict[str, Any]] = []
    for pid in sorted(extract_provisions(text))[:limit]:
        act, num = pid.split(":", 1)
        try:
            item = await svc.get_provision(act, num)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Statute lookup failed", provision=pid, error=str(exc)[:200])
            item = None
        if item is not None:
            items.append(item.model_dump())
    if not items:
        return [], ""
    lines = []
    for it in items:
        maps = [
            f"{m.get('to_act', '').upper()} {m.get('to_number', '')}{'' if m.get('verified') else ' (unverified mapping)'}"
            for m in (it.get("mappings") or [])
            if m.get("to_act") and m.get("to_act") != it.get("act_id")
        ]
        lines.append(
            f"- {it.get('act_title')} {it.get('provision_type', 'section').capitalize()} {it.get('number')}: {it.get('heading')}\n"
            f"  Text: {(it.get('text') or '')[:1500]}\n"
            f"  Corresponds to: {', '.join(maps) or 'no mapping on record'}"
        )
    return items, "STATUTE TEXT (VerdictIQ statute database; quote statutory language only from here):\n" + "\n".join(lines)


class LegalIntelligenceService:
    """Court memo, similarity matrix, grounded chat and JurisConsult."""

    @property
    def ai(self):  # resolved lazily so tests can swap the factory
        return create_ai_provider()

    # 1. Court-ready written submissions ───────────────────────────────── #
    async def generate_court_memo(
        self,
        session: ResearchSession,
        court_type: str = "High Court",
        party_side: str = "Petitioner",
    ) -> dict[str, Any]:
        judgments = list(session.judgments or [])[:6]
        precedents = []
        for j in judgments:
            pt = precedent_text(j)
            precedents.append({
                "title": j.title,
                "citation": j.citation or "",
                "court": j.court or "",
                "decisionDate": j.decision_date or "",
                "sourceText": (pt.body or pt.holding)[:1200],
            })

        prompt = f"""Draft formal Written Submissions for an Indian court.
Court: {court_type}
On behalf of: {party_side}
Matter: {session.title}

CASE FACTS:
{(session.case_facts or '')[:2500]}

RETRIEVED PRECEDENTS (the ONLY authorities you may cite; quote holdings ONLY from their sourceText):
{json.dumps(precedents, indent=2, ensure_ascii=False)}

Return strict JSON with keys:
courtHeader, causeTitle, documentTitle, synopsis,
listOfDates: [{{date, event}}]  (only dates stated in the facts; use "Not stated" otherwise),
questionsOfLaw: [string starting with "Whether"],
submissions: [{{groundHeading, argument, citedPrecedent: {{title, citation, ratioQuote, applicationToCase}} or null}}],
precedentsDistinguished: [{{adverseArgument, distinguishingFactor}}],
prayer.
Rules: never invent a case, citation, date or section number. If no retrieved precedent supports a ground, set citedPrecedent to null."""

        resp = await self.ai.generate(
            AIRequest(
                prompt=prompt,
                system_prompt="You are a meticulous Indian litigation drafter. Output valid JSON only.",
                response_format="json_object",
                temperature=0.1,
                max_tokens=4096,
                metadata={"purpose": "court_memo"},
            )
        )
        data = resp.parse_as_json()
        warnings = self._verify_memo_citations(data, judgments)
        data["warnings"] = warnings
        data["fullDraftMarkdown"] = self._format_court_memo_markdown(data)
        data["modelUsed"] = f"{resp.provider}:{resp.model}"
        return data

    def _verify_memo_citations(self, data: dict[str, Any], judgments: list[Judgment]) -> list[str]:
        warnings: list[str] = []
        for sub in data.get("submissions") or []:
            cp = sub.get("citedPrecedent") if isinstance(sub, dict) else None
            if not isinstance(cp, dict):
                continue
            match = _title_match(str(cp.get("title", "")), judgments)
            if match is None:
                cp["verified"] = False
                warnings.append(f"'{cp.get('title', '')}' is not among the retrieved precedents — verify before filing.")
                continue
            cp["judgmentId"] = match.id
            cp["citation"] = match.citation or cp.get("citation", "")
            pt = precedent_text(match)
            quote_ok = _quote_supported(str(cp.get("ratioQuote", "")), f"{pt.body} {pt.holding}")
            cp["verified"] = quote_ok
            if not quote_ok:
                warnings.append(f"Quoted holding attributed to '{match.title}' was not found in its stored text — check the judgment.")
        return warnings

    def _format_court_memo_markdown(self, data: dict[str, Any]) -> str:
        lines = [
            f"# {data.get('courtHeader', '')}",
            f"### {data.get('causeTitle', '')}",
            f"**{data.get('documentTitle', 'WRITTEN SUBMISSIONS')}**",
            "\n---\n",
            "## 1. SYNOPSIS",
            str(data.get("synopsis", "")),
            "\n## 2. LIST OF DATES AND EVENTS",
            "| Date | Event |",
            "| :--- | :--- |",
        ]
        for item in data.get("listOfDates") or []:
            if isinstance(item, dict):
                lines.append(f"| **{item.get('date', '')}** | {item.get('event', '')} |")
        lines.extend(["\n## 3. QUESTIONS OF LAW", ""])
        lines.extend(f"{i}. {q}" for i, q in enumerate(data.get("questionsOfLaw") or [], 1))
        lines.extend(["\n## 4. SUBMISSIONS", ""])
        for sub in data.get("submissions") or []:
            if not isinstance(sub, dict):
                continue
            lines.append(f"### {sub.get('groundHeading', '')}")
            lines.append(str(sub.get("argument", "")))
            cp = sub.get("citedPrecedent")
            if isinstance(cp, dict):
                flag = "" if cp.get("verified") else " ⚠️ *unverified — check before filing*"
                lines.append(f"> **Authority**: *{cp.get('title', '')}* [{cp.get('citation', '')}]{flag}")
                if cp.get("ratioQuote"):
                    lines.append(f"> *Holding*: \"{cp.get('ratioQuote')}\"")
                if cp.get("applicationToCase"):
                    lines.append(f"> *Application*: {cp.get('applicationToCase')}\n")
        if data.get("precedentsDistinguished"):
            lines.extend(["## 5. ANTICIPATED CONTENTIONS AND REPLIES", ""])
            for d in data["precedentsDistinguished"]:
                if isinstance(d, dict):
                    lines.append(f"- **Contention**: {d.get('adverseArgument', '')}")
                    lines.append(f"  - **Reply**: {d.get('distinguishingFactor', '')}")
        lines.extend(["\n## 6. PRAYER", str(data.get("prayer", ""))])
        return "\n".join(lines)

    # 2. Explainable similarity matrix ─────────────────────────────────── #
    def compute_similarity_matrix(self, session: ResearchSession) -> dict[str, Any]:
        dimensions = [
            {"key": "factual", "label": "Factual Alignment", "weight": WEIGHTS["factual"], "icon": "Layers"},
            {"key": "statutory", "label": "Statutory Alignment", "weight": WEIGHTS["statutory"], "icon": "BookOpen"},
            {"key": "procedural", "label": "Procedural Posture", "weight": WEIGHTS["procedural"], "icon": "GitCommit"},
            {"key": "relief", "label": "Relief Congruence", "weight": WEIGHTS["relief"], "icon": "ShieldCheck"},
            {"key": "ratio", "label": "Ratio Applicability", "weight": WEIGHTS["ratio"], "icon": "Scale"},
        ]
        judgments = list(session.judgments or [])
        issues, sections = session_issue_context(session)
        results = score_precedents(session.case_facts or "", issues, sections, [precedent_text(j) for j in judgments])

        rows = []
        for j, r in zip(judgments, results, strict=True):
            rows.append({
                "judgmentId": j.id,
                "title": j.title,
                "citation": j.citation or "",
                "court": j.court or "",
                "judgmentDate": j.decision_date or "",
                "compositeScore": round(r.composite),
                # 0–100 integers for the UI; None = not measurable from available text
                "scores": {k: (None if v is None else round(v * 100)) for k, v in r.scores.items()},
                "keyDistinction": self._distinction(j, r.evidence),
                "evidence": r.evidence,
            })
        rows.sort(key=lambda x: x["compositeScore"], reverse=True)
        return {
            "sessionId": session.id,
            "sessionTitle": session.title,
            "dimensions": dimensions,
            "matrix": rows,
            "totalJudgments": len(rows),
            "method": "lexical-interim-v1",
            "methodNote": "Scores are measured from the stored text of each judgment (TF-IDF overlap, shared statutory "
            "provisions, procedural stage and relief cues). 'n/a' means the dimension could not be measured.",
        }

    @staticmethod
    def _distinction(j: Judgment, ev: dict[str, Any]) -> str:
        parts = []
        court = j.court or ""
        if "supreme court" in court.lower():
            parts.append("Supreme Court decision — binding on all courts under Article 141.")
        elif "high court" in court.lower():
            parts.append(f"{court} decision — binding within its jurisdiction, persuasive elsewhere.")
        if ev.get("sharedProvisions"):
            parts.append("Shared provisions: " + ", ".join(ev["sharedProvisions"]) + ".")
        elif ev.get("userProvisions") and ev.get("precedentProvisions"):
            parts.append("No overlapping provisions detected in the stored text.")
        if ev.get("userStage") and ev.get("precedentStage") and not set(ev["userStage"]) & set(ev["precedentStage"]):
            parts.append(f"Different procedural stage ({', '.join(ev['precedentStage'])}).")
        return " ".join(parts) or "Insufficient stored text to explain the match."

    # 3. Grounded chat over session precedents ─────────────────────────── #
    async def chat_with_precedents(
        self,
        session: ResearchSession,
        message: str,
        history: list[dict[str, str]] | None = None,
        db: Any = None,
    ) -> dict[str, Any]:
        judgments = list(session.judgments or [])[:8]
        statute_items, statute_block = await statute_context(db, message)
        corpus = []
        for i, j in enumerate(judgments, 1):
            pt = precedent_text(j)
            corpus.append({"ref": i, "title": j.title, "citation": j.citation or "", "court": j.court or "", "text": (pt.body or pt.holding)[:900]})

        system_prompt = f"""You answer questions about ONE legal matter using ONLY the retrieved precedents below.
MATTER: {session.title}
FACTS: {(session.case_facts or '')[:1800]}

RETRIEVED PRECEDENTS:
{json.dumps(corpus, indent=2, ensure_ascii=False)}

Rules:
1. Cite precedents by their exact title in bold. Never cite a case that is not listed above.
2. If the precedents do not address the question, say exactly: "The retrieved precedents for this session do not address this point." You may then add general principles, clearly labelled as general and unverified.
3. Do not invent section numbers, dates or quotations. Quote only from the 'text' fields.
4. Be concise and structured (headings, bullets).

{statute_block}"""

        messages = _history_messages(history, message, limit=6) + [ChatMessage(role="user", content=message)]
        resp = await self.ai.generate(
            AIRequest(messages=messages, system_prompt=system_prompt, temperature=0.1, max_tokens=2048, metadata={"purpose": "session_chat"})
        )
        answer = resp.content
        citations = [
            {"judgmentId": j.id, "title": j.title, "citation": j.citation or "", "court": j.court or ""}
            for j in cited_judgments(answer, judgments)
        ]
        return {
            "answer": answer,
            "citations": citations,
            "statutoryProvisions": statute_items,
            "suggestedFollowUps": [
                "Which of these precedents is closest on facts, and why?",
                "How could opposing counsel distinguish the strongest precedent?",
                "Draft grounds relying only on these precedents.",
            ],
            "sessionId": session.id,
            "modelUsed": f"{resp.provider}:{resp.model}",
        }

    # 4. JurisConsult ─────────────────────────────────────────────────── #
    async def execute_jurisconsult(
        self,
        message: str,
        history: list[dict[str, str]] | None = None,
        session: ResearchSession | None = None,
        focus_precedent: dict[str, Any] | str | None = None,
        db: Any = None,
    ) -> dict[str, Any]:
        context_blocks: list[str] = []
        statute_items, statute_block = await statute_context(db, message)
        if statute_block:
            context_blocks.append(statute_block)
        session_titles: list[str] = []
        if session is not None:
            rows = []
            for j in list(session.judgments or [])[:6]:
                pt = precedent_text(j)
                session_titles.append(j.title)
                rows.append(f"- {j.title} [{j.court or 'court n/a'}{', ' + j.citation if j.citation else ''}]: {(pt.holding or pt.body)[:220]}")
            context_blocks.append(
                f"ACTIVE MATTER: {session.title}\nFACTS: {(session.case_facts or '')[:1000]}\n"
                f"RETRIEVED PRECEDENTS:\n" + ("\n".join(rows) or "none")
            )
        if isinstance(focus_precedent, dict) and focus_precedent.get("title"):
            fp = focus_precedent
            context_blocks.append(
                "FOCUS PRECEDENT:\n"
                f"- {fp.get('title')} [{fp.get('court', '')}, {fp.get('citation', '')}]\n"
                f"- Summary/ratio on record: {fp.get('ratioDecidendi') or fp.get('ratio_decidendi') or fp.get('aiSummary') or 'n/a'}\n"
                f"- Why it was matched: {fp.get('whyItMatches', 'n/a')}"
            )
        elif isinstance(focus_precedent, str) and focus_precedent.strip():
            context_blocks.append(f"FOCUS PRECEDENT: {focus_precedent.strip()}")

        system_prompt = (
            "You are VerdictIQ JurisConsult, an assistant for Indian legal research (Constitution, BNS/BNSS/BSA and "
            "IPC/CrPC/Evidence Act, CPC, NI Act, Limitation, Arbitration, Commercial Courts).\n"
            "Rules:\n"
            "- Greetings or questions about yourself: reply briefly and naturally; no legal brief.\n"
            "- Never invent case names, citations, quotations or section numbers. If unsure of a citation, say "
            "'citation to be verified' instead of guessing.\n"
            "- For IPC↔BNS / CrPC↔BNSS correspondences use the 'Corresponds to' rows in STATUTE TEXT when present; "
            "otherwise mark them 'verify against the bare act'.\n"
            "- Prefer the retrieved/focus precedents below when relevant and say when you rely on general knowledge.\n"
            "- Use markdown: short headings, bullets, bold case names.\n\n"
            + "\n\n".join(context_blocks)
        )
        messages = _history_messages(history, message, limit=6) + [ChatMessage(role="user", content=message)]
        resp = await self.ai.generate(
            AIRequest(messages=messages, system_prompt=system_prompt, temperature=0.15, max_tokens=2048, metadata={"purpose": "jurisconsult"})
        )
        answer = resp.content
        return {
            "answer": answer,
            "detectedCases": extract_case_names(answer, limit=5),
            "statutoryProvisions": statute_items,
            "reportedJudgments": [],
            "suggestedFollowUps": self._followups(message),
            "modelUsed": resp.model,
            "provider": resp.provider,
            "groundedIn": session_titles,
        }

    @staticmethod
    def _followups(query: str) -> list[str]:
        q = query.lower()
        if any(w in q for w in ("bail", "438", "439", "arrest")):
            return [
                "What factors do courts weigh for anticipatory bail?",
                "Which Supreme Court precedents govern arrest without notice?",
                "Draft grounds for an anticipatory bail application.",
            ]
        if any(w in q for w in ("article", "writ", "constitution")):
            return [
                "How do Article 32 and Article 226 remedies differ?",
                "What must a writ petition plead to be maintainable?",
                "Which precedents define the scope of Article 21?",
            ]
        if any(w in q for w in ("bns", "ipc", "bnss", "crpc")):
            return [
                "Which code applies to an offence committed before 1 July 2024?",
                "Show the BNS provision corresponding to this IPC section.",
                "How do courts treat pending cases after the new codes?",
            ]
        return [
            "What is the leading Supreme Court precedent on this point?",
            "How could opposing counsel distinguish this?",
            "Draft written submissions on this point.",
        ]


legal_intel_service = LegalIntelligenceService()
