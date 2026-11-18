"""
Deterministic BNS / BNSS / BSA transition helper.

``which_code_applies`` is a pure function. Every outcome cites a statutory
basis. Unsettled High Court conflict is returned as a warning, not a guess.
"""

from __future__ import annotations

from datetime import date
from typing import Any, Iterable

COMMENCEMENT = date(2024, 7, 1)

# rule id → statutory basis (provision ID) → what it decides.
# Conditions are evaluated in ``which_code_applies``; this table is the legal source list.
RULES: dict[str, dict[str, str]] = {
    "commencement": {
        "provision": "bns:1; bnss:1; bsa:1",
        "explanation": (
            "The Bharatiya Nyaya Sanhita, 2023, the Bharatiya Nagarik Suraksha Sanhita, 2023 "
            "and the Bharatiya Sakshya Adhiniyam, 2023 come into force on the date appointed "
            "by Central Government notification. That appointed date is 1 July 2024."
        ),
    },
    "bns_358_savings": {
        "provision": "bns:358(2)",
        "explanation": (
            "BNS s.358(2) saves the previous operation of the IPC, including any penalty or "
            "punishment incurred for an offence against the IPC, and allows a proceeding or "
            "remedy in respect of such penalty or punishment to be instituted, continued or "
            "enforced as if the IPC had not been repealed. Offences committed before 1 July 2024 "
            "are therefore assessed under the IPC for substantive purposes."
        ),
    },
    "bnss_531_pending": {
        "provision": "bnss:531(2)(a)",
        "explanation": (
            "BNSS s.531(2)(a) provides that if, immediately before commencement, any appeal, "
            "application, trial, inquiry or investigation is pending, it shall be disposed of, "
            "continued, held or made in accordance with the Code of Criminal Procedure, 1973."
        ),
    },
    "bnss_new_proceeding_old_offence": {
        "provision": "bnss:531(2)(a) (by negative implication; High Courts differ)",
        "explanation": (
            "BNSS s.531(2)(a) only speaks to matters pending immediately before commencement. "
            "Whether a fresh investigation, FIR or trial started on or after 1 July 2024 for a "
            "pre-commencement IPC offence is governed by the BNSS is contested across High Courts. "
            "This engine applies BNSS to the new proceeding and flags the conflict."
        ),
    },
    "bsa_170_pending": {
        "provision": "bsa:170(2)",
        "explanation": (
            "BSA s.170(2) provides that if, immediately before commencement, any application, "
            "trial, inquiry, investigation, proceeding or appeal is pending, it shall be dealt "
            "with under the Indian Evidence Act, 1872 as then in force."
        ),
    },
    "bsa_applies_to_proceedings": {
        "provision": "bsa:1(2)",
        "explanation": (
            "BSA s.1(2) applies the Adhiniyam to all judicial proceedings in or before any Court "
            "(with stated exceptions) from commencement. New proceedings begun on or after "
            "1 July 2024 are therefore treated as governed by the BSA, subject to s.170(2) for "
            "matters already pending."
        ),
    },
}

ACT_LABEL = {
    "ipc": "IPC",
    "bns": "BNS, 2023",
    "crpc": "Cr.P.C.",
    "bnss": "BNSS, 2023",
    "iea": "IEA",
    "bsa": "BSA, 2023",
    "ni_act": "N.I. Act",
    "cpc": "CPC",
    "constitution": "Constitution",
}

def _as_date(value: date | str | None) -> date | None:
    if value is None or value == "":
        return None
    if isinstance(value, date):
        return value
    return date.fromisoformat(str(value)[:10])


def _pending_immediately_before(
    fir_date: date | None,
    proceeding_started_on: date | None,
    proceeding_stage: str,
) -> bool:
    """True when a criminal process was already on foot before 1 July 2024."""
    if proceeding_started_on is not None:
        return proceeding_started_on < COMMENCEMENT
    if fir_date is not None and fir_date < COMMENCEMENT:
        # An FIR before commencement means an investigation had started; s.531(2)(a)
        # covers a pending investigation unless the caller marks the matter as not pending.
        stage = (proceeding_stage or "").strip().lower()
        if stage in {"closed", "not_pending", "concluded"}:
            return False
        return True
    return False


def _split_pid(pid: str) -> tuple[str, str]:
    if ":" not in pid:
        return "", pid.lower()
    act, number = pid.split(":", 1)
    return act.lower(), number.lower()


def _cite(act: str, number: str) -> str:
    label = ACT_LABEL.get(act, act.upper())
    if act == "constitution":
        return f"Article {number} of the Constitution"
    if act == "cpc" and number.startswith("o") and "r" in number:
        return f"{number} {label}"
    return f"Section {number} {label}"


def _dual_phrase(src: str, dest: str | None) -> str:
    sa, sn = _split_pid(src)
    left = _cite(sa, sn)
    if not dest or dest == src:
        return left
    da, dn = _split_pid(dest)
    return f"{left} (now {_cite(da, dn)})"


def which_code_applies(
    offence_date: date | str | None,
    fir_date: date | str | None,
    proceeding_stage: str,
    proceeding_started_on: date | str | None,
    sections: Iterable[str],
    mappings: dict[str, list[dict[str, Any]]] | None = None,
) -> dict[str, Any]:
    """
    Decide which substantive / procedural / evidence code applies.

    ``sections`` are provision IDs (``ipc:302``) or raw citations; unknown IDs are
    passed through with ``verified=false``.
    """
    od = _as_date(offence_date)
    fd = _as_date(fir_date)
    started = _as_date(proceeding_started_on)
    reasoning: list[dict[str, str]] = []
    warnings: list[str] = []

    reasoning.append(
        {
            "rule": "commencement",
            "provision": RULES["commencement"]["provision"],
            "explanation": RULES["commencement"]["explanation"],
        }
    )

    pending = _pending_immediately_before(fd, started, proceeding_stage)

    if od is None:
        substantive_law = "unknown"
        warnings.append(
            "Offence date is missing, so the substantive code cannot be fixed. "
            "BNS s.358 savings turn on when the offence was committed."
        )
    elif od < COMMENCEMENT:
        substantive_law = "ipc"
        reasoning.append(
            {
                "rule": "bns_358_savings",
                "provision": RULES["bns_358_savings"]["provision"],
                "explanation": RULES["bns_358_savings"]["explanation"],
            }
        )
    else:
        substantive_law = "bns"
        reasoning.append(
            {
                "rule": "commencement",
                "provision": "bns:1",
                "explanation": (
                    "The alleged offence is on or after 1 July 2024, so the Bharatiya Nyaya "
                    "Sanhita, 2023 is the substantive law (BNS s.1, notified commencement)."
                ),
            }
        )

    contested_new_proceeding = False
    new_proceeding_after = (fd is not None and fd >= COMMENCEMENT) or (
        started is not None and started >= COMMENCEMENT
    )
    if pending:
        procedural_law = "crpc"
        reasoning.append(
            {
                "rule": "bnss_531_pending",
                "provision": RULES["bnss_531_pending"]["provision"],
                "explanation": RULES["bnss_531_pending"]["explanation"],
            }
        )
    elif od is not None and od < COMMENCEMENT and new_proceeding_after:
        procedural_law = "bnss"
        contested_new_proceeding = True
        reasoning.append(
            {
                "rule": "bnss_new_proceeding_old_offence",
                "provision": RULES["bnss_new_proceeding_old_offence"]["provision"],
                "explanation": RULES["bnss_new_proceeding_old_offence"]["explanation"],
            }
        )
        warnings.append(
            "High Courts differ on whether BNSS applies to a new FIR, investigation or trial "
            "started on or after 1 July 2024 for an offence committed earlier under the IPC. "
            "Cite both Cr.P.C. and BNSS provisions until the question is settled. "
            "Basis: BNSS s.531(2)(a) (pending-matter savings only)."
        )
    elif od is not None and od >= COMMENCEMENT:
        procedural_law = "bnss"
        reasoning.append(
            {
                "rule": "commencement",
                "provision": "bnss:1",
                "explanation": (
                    "The offence is on or after 1 July 2024 and no pre-commencement proceeding is "
                    "pending, so procedure is under the Bharatiya Nagarik Suraksha Sanhita, 2023 "
                    "(BNSS s.1, notified commencement)."
                ),
            }
        )
    elif new_proceeding_after:
        procedural_law = "bnss"
        reasoning.append(
            {
                "rule": "commencement",
                "provision": "bnss:1",
                "explanation": (
                    "The FIR or proceeding started on or after 1 July 2024, and nothing is shown "
                    "as pending immediately before commencement, so BNSS is applied (BNSS s.1)."
                ),
            }
        )
    else:
        procedural_law = "unknown"
        warnings.append(
            "FIR date and proceeding start date are missing, so BNSS s.531(2)(a) cannot be "
            "applied with confidence. Supply those dates before choosing Cr.P.C. or BNSS."
        )

    if pending:
        evidence_law = "iea"
        reasoning.append(
            {
                "rule": "bsa_170_pending",
                "provision": RULES["bsa_170_pending"]["provision"],
                "explanation": RULES["bsa_170_pending"]["explanation"],
            }
        )
    else:
        evidence_law = "bsa"
        reasoning.append(
            {
                "rule": "bsa_applies_to_proceedings",
                "provision": RULES["bsa_applies_to_proceedings"]["provision"],
                "explanation": RULES["bsa_applies_to_proceedings"]["explanation"],
            }
        )

    converted: list[dict[str, Any]] = []
    dual_bits: list[str] = []
    for raw in sections or []:
        pid = raw.strip().lower()
        if not pid:
            continue
        if ":" not in pid:
            pid = f"unknown:{pid}"
        act, number = _split_pid(pid)
        targets: list[dict[str, Any]] = []
        verified = False
        if mappings is not None:
            hits = mappings.get(pid) or []
            for hit in hits:
                targets.append(hit)
            verified = bool(hits) and all(bool(h.get("verified")) for h in hits)
        elif act in {"ni_act", "cpc", "constitution"}:
            targets = [{"id": pid, "verified": True}]
            verified = True
        else:
            verified = False

        converted.append({"from": pid, "to": targets, "verified": verified})
        dest = None
        if targets:
            dest = targets[0].get("id")
        dual_bits.append(_dual_phrase(pid, dest))

    return {
        "substantive_law": substantive_law,
        "procedural_law": procedural_law,
        "evidence_law": evidence_law,
        "converted_sections": converted,
        "dual_citation_text": "; ".join(dual_bits),
        "reasoning": reasoning,
        "warnings": warnings,
        "contested_new_proceeding": contested_new_proceeding,
    }
