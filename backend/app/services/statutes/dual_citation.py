"""
Dual citation for pleadings drafted around the 1 July 2024 changeover:
"Section 438 CrPC" → "Section 438 CrPC (now Section 482 BNSS)";
"Section 103 BNS"  → "Section 103 BNS (formerly Section 302 IPC)".
Uses the statute DB mapping table; unverified rows are marked "(verify)". Never invents a mapping.
"""

from __future__ import annotations

import re
from typing import Any

from app.services.scoring.similarity import extract_provisions
from app.services.statutes.transition_engine import _act, _num

OLD_CODES = {"ipc", "crpc", "iea"}
NEW_CODES = {"bns", "bnss", "bsa"}
_NEW_NAMES = re.compile(r"\b(BNS|BNSS|BSA|Bharatiya)\b", re.IGNORECASE)
_OLD_NAMES = re.compile(r"\b(IPC|Cr\.?\s?P\.?\s?C|Penal Code|Criminal Procedure|Evidence Act)\b", re.IGNORECASE)


async def dual_cite(lines: list[str], db: Any) -> list[str]:
    if db is None:
        return lines
    from app.services.statutes.statute_service import StatuteService

    svc = StatuteService(db)
    out: list[str] = []
    for line in lines:
        ids = sorted(extract_provisions(line))
        acts = {i.split(":", 1)[0] for i in ids}
        # Leave lines that already cite both regimes, or that cite several sections/acts, as written.
        if len(ids) != 1 or (acts & OLD_CODES and acts & NEW_CODES) or re.search(r"\b(now|formerly|earlier)\b", line, re.I):
            out.append(line)
            continue
        act, num = ids[0].split(":", 1)
        if act not in OLD_CODES | NEW_CODES:
            out.append(line)
            continue
        other_named = _NEW_NAMES if act in OLD_CODES else _OLD_NAMES
        if other_named.search(line):  # e.g. "Section 438 CrPC / 482 BNSS" already dual-cited
            out.append(line)
            continue
        mapping = await svc.map_section(act, num) or {}
        targets = mapping.get("to") or []
        if not targets:
            out.append(line)
            continue
        label = "now" if act in OLD_CODES else "formerly"
        parts = " / ".join(f"Section {_num(t.get('number', ''))} {_act(t.get('act', ''))}" for t in targets)
        flag = "" if mapping.get("verified") else " — verify"
        out.append(f"{line.rstrip()} ({label} {parts}{flag})")
    return out
