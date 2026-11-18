"""
Transition engine: which criminal code governs a matter that straddles 1 July 2024
(commencement of the Bharatiya Nyaya Sanhita, Bharatiya Nagarik Suraksha Sanhita and
Bharatiya Sakshya Adhiniyam).

Design rules (golden rule: never invent law):
- Every conclusion carries the provision it rests on; the provision's text is fetched
  from the VerdictIQ statute DB when available so the user can read the basis.
- Points on which High Courts have taken different views are returned as warnings,
  not as confident answers. The engine recommends dual citation in those cases.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Any

from app.services.scoring.similarity import extract_provisions

COMMENCEMENT = date(2024, 7, 1)

ACT_DISPLAY = {"ipc": "IPC", "bns": "BNS", "crpc": "CrPC", "bnss": "BNSS", "iea": "Evidence Act", "bsa": "BSA",
               "cpc": "CPC", "ni_act": "NI Act", "constitution": "Constitution"}


def _num(number: str) -> str:
    """Display form: 498a -> 498A, 318(4) unchanged."""
    return str(number).upper()


def _act(slug: str) -> str:
    return ACT_DISPLAY.get(str(slug).lower(), str(slug).upper())

STAGES = ("investigation", "bail", "anticipatory_bail", "trial", "appeal", "revision", "quashing", "other")

# Savings / repeal provisions the conclusions rest on (fetched from the statute DB for display).
BASIS = {
    "substantive_old": [("constitution", "20"), ("bns", "358")],
    "substantive_new": [("bns", "358")],
    "procedure": [("bnss", "531")],
    "evidence": [("bsa", "170")],
}


@dataclass
class TransitionResult:
    substantive_law: str
    procedural_law: str
    evidence_law: str
    converted_sections: list[dict[str, Any]] = field(default_factory=list)
    dual_citation_text: str = ""
    reasoning: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "substantive_law": self.substantive_law,
            "procedural_law": self.procedural_law,
            "evidence_law": self.evidence_law,
            "converted_sections": self.converted_sections,
            "dual_citation_text": self.dual_citation_text,
            "reasoning": self.reasoning,
            "warnings": self.warnings,
        }


def decide(
    offence_date: date,
    fir_date: date | None,
    proceeding_stage: str,
    proceeding_started_on: date | None,
) -> TransitionResult:
    """Pure rule table (no DB access) — unit-testable."""
    stage = proceeding_stage if proceeding_stage in STAGES else "other"
    reasoning: list[dict[str, Any]] = []
    warnings: list[str] = []

    # R1 — substantive law follows the date of the offence.
    if offence_date < COMMENCEMENT:
        substantive = "IPC (Indian Penal Code, 1860)"
        reasoning.append({
            "rule": "R1-substantive-old",
            "provision": "Article 20(1) Constitution; BNS s.358 (repeal and savings)",
            "explanation": "The offence was committed before 1 July 2024. An offence is tried and punished under the law "
                           "in force when it was committed, so the IPC definitions and punishments apply.",
        })
    else:
        substantive = "BNS (Bharatiya Nyaya Sanhita, 2023)"
        reasoning.append({
            "rule": "R1-substantive-new",
            "provision": "BNS (in force from 1 July 2024)",
            "explanation": "The offence was committed on or after 1 July 2024, so the BNS applies.",
        })

    # R2 — procedure: proceedings pending before commencement continue under the CrPC.
    started = proceeding_started_on or fir_date
    if started is not None and started < COMMENCEMENT:
        procedural = "CrPC (Code of Criminal Procedure, 1973)"
        reasoning.append({
            "rule": "R2-procedure-pending",
            "provision": "BNSS s.531(2)(a)",
            "explanation": "Proceedings (investigation, inquiry, trial, appeal or application) pending immediately before "
                           "1 July 2024 continue to be dealt with under the CrPC.",
        })
        if proceeding_started_on is None and stage in ("bail", "anticipatory_bail", "appeal", "revision", "quashing"):
            warnings.append(
                "The FIR predates 1 July 2024, but this application may have been filed later. High Courts have differed "
                "on whether a fresh application/appeal filed after commencement in such a case is governed by the CrPC "
                "(as part of the pending proceeding) or the BNSS. Cite both provisions."
            )
    else:
        procedural = "BNSS (Bharatiya Nagarik Suraksha Sanhita, 2023)"
        reasoning.append({
            "rule": "R2-procedure-new",
            "provision": "BNSS s.531(1) (repeal of CrPC); BNSS in force from 1 July 2024",
            "explanation": "No proceeding was pending before 1 July 2024 on the facts given, so the BNSS procedure applies.",
        })
        if offence_date < COMMENCEMENT:
            warnings.append(
                "Old offence, new proceeding: substantive law is the IPC but procedure is the BNSS. Several High Courts "
                "have addressed such 'mixed' cases with differing reasoning — use dual citation (e.g. 'Section 438 CrPC / "
                "Section 482 BNSS')."
            )

    # R3 — evidence follows the procedural regime of the proceeding.
    if started is not None and started < COMMENCEMENT:
        evidence = "Indian Evidence Act, 1872"
        reasoning.append({
            "rule": "R3-evidence-pending",
            "provision": "BSA s.170 (repeal and savings)",
            "explanation": "Proceedings pending before 1 July 2024 continue under the Indian Evidence Act.",
        })
    else:
        evidence = "BSA (Bharatiya Sakshya Adhiniyam, 2023)"
        reasoning.append({
            "rule": "R3-evidence-new",
            "provision": "BSA (in force from 1 July 2024)",
            "explanation": "Proceedings commenced on or after 1 July 2024 apply the BSA.",
        })

    if fir_date and fir_date < offence_date:
        warnings.append("The FIR date is earlier than the offence date — please check the dates entered.")
    return TransitionResult(substantive_law=substantive, procedural_law=procedural, evidence_law=evidence,
                            reasoning=reasoning, warnings=warnings)


async def which_code_applies(
    db: Any,
    offence_date: date,
    fir_date: date | None,
    proceeding_stage: str,
    proceeding_started_on: date | None,
    sections: list[str],
) -> dict[str, Any]:
    """Rule table + section conversion + statutory text of the provisions relied on."""
    from app.services.statutes.statute_service import StatuteService

    result = decide(offence_date, fir_date, proceeding_stage, proceeding_started_on)
    svc = StatuteService(db)

    # Attach the actual text of the savings provisions (grounding the reasoning).
    for item in result.reasoning:
        refs = BASIS["procedure"] if item["rule"].startswith("R2") else BASIS["evidence"] if item["rule"].startswith("R3") else (
            BASIS["substantive_old"] if item["rule"] == "R1-substantive-old" else BASIS["substantive_new"])
        texts = []
        for act, num in refs:
            prov = await svc.get_provision(act, num)
            if prov is not None:
                texts.append({"act": prov.act_title, "number": prov.number, "heading": prov.heading, "text": prov.text[:1200]})
        item["provision_text"] = texts

    # Convert the sections the user typed.
    ids: list[str] = []
    for s in sections:
        found = sorted(extract_provisions(s)) or sorted(extract_provisions(f"Section {s}"))
        ids.extend(found)
    converted, dual_parts = [], []
    for pid in dict.fromkeys(ids):
        act, num = pid.split(":", 1)
        mapping = await svc.map_section(act, num) or {}
        targets = mapping.get("to") or []
        converted.append({
            "from": f"{_act(act)} {_num(num)}",
            "to": [f"{_act(t.get('act', ''))} {_num(t.get('number', ''))}" for t in targets],
            "verified": bool(mapping.get("verified")),
            "heading": (mapping.get("from") or {}).get("heading", ""),
        })
        if targets:
            new = " / ".join(f"Section {_num(t.get('number'))} {_act(t.get('act', ''))}" for t in targets)
            dual_parts.append(f"Section {_num(num)} {_act(act)} (now {new})")
        else:
            dual_parts.append(f"Section {_num(num)} {_act(act)}")
            result.warnings.append(f"No verified correspondence found for {_act(act)} {num} — check the comparative table.")
        if not mapping.get("verified") and targets:
            result.warnings.append(f"The mapping for {_act(act)} {num} is not marked verified in the statute database.")
    result.converted_sections = converted
    result.dual_citation_text = "; ".join(dual_parts)
    return result.to_dict()
