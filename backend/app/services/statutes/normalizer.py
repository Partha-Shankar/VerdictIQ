"""
Extract canonical provision IDs from free-text Indian legal citations.

IDs follow docs/parallel/README.md §2.1: ``<act>:<number>``, lowercase, no spaces.
"""

from __future__ import annotations

import re

from app.services.statutes.statute_service import ACT_ALIASES, normalize_act, normalize_number

_ROMAN = {
    "i": 1,
    "ii": 2,
    "iii": 3,
    "iv": 4,
    "v": 5,
    "vi": 6,
    "vii": 7,
    "viii": 8,
    "ix": 9,
    "x": 10,
    "xi": 11,
    "xii": 12,
    "xiii": 13,
    "xiv": 14,
    "xv": 15,
    "xvi": 16,
    "xvii": 17,
    "xviii": 18,
    "xix": 19,
    "xx": 20,
    "xxi": 21,
    "xxii": 22,
    "xxiii": 23,
    "xxiv": 24,
    "xxv": 25,
    "xxvi": 26,
    "xxvii": 27,
    "xxviii": 28,
    "xxix": 29,
    "xxx": 30,
    "xxxi": 31,
    "xxxii": 32,
    "xxxiii": 33,
    "xxxiv": 34,
    "xxxv": 35,
    "xxxvi": 36,
    "xxxvii": 37,
    "xxxviii": 38,
    "xxxix": 39,
    "xl": 40,
    "xli": 41,
    "xlii": 42,
    "xliii": 43,
    "xliv": 44,
    "xlv": 45,
    "xlvi": 46,
    "xlvii": 47,
    "xlviii": 48,
    "xlix": 49,
    "l": 50,
}

_ACT_PHRASE = (
    r"(?:the\s+)?"
    r"(?:"
    r"code of criminal procedure|"
    r"criminal procedure code|"
    r"code of civil procedure|"
    r"civil procedure code|"
    r"indian penal code|"
    r"penal code|"
    r"indian evidence act|"
    r"evidence act|"
    r"negotiable instruments act|"
    r"n\.?\s*i\.?\s*act|"
    r"ni act|"
    r"bharatiya nyaya sanhita|"
    r"bharatiya nagarik suraksha sanhita|"
    r"bharatiya sakshya adhiniyam|"
    r"nyaya sanhita|"
    r"nagarik suraksha sanhita|"
    r"sakshya adhiniyam|"
    r"constitution(?:\s+of\s+india)?"
    r"|cr\.?\s*p\.?\s*c\.?"
    r"|c\.?\s*r\.?\s*p\.?\s*c\.?"
    r"|c\.?\s*p\.?\s*c\.?"
    r"|i\.?\s*p\.?\s*c\.?"
    r"|bnss|bns|bsa|crpc|ipc|cpc|iea|nia"
    r")"
)

_NUM = r"\d+(?:-[A-Za-z]|[A-Za-z])?(?:\s*\(\s*\d+[A-Za-z]?\s*\))?"

_ORDER_RE = re.compile(
    r"\bOrder\s+([IVXLC]+|\d+)\s*,?\s*Rule\s+(\d+[A-Za-z]?)\b(?:\s*(?:of\s+(?:the\s+)?)?(CPC|C\.P\.C\.?|Code of Civil Procedure))?",
    re.I,
)

_ART_RE = re.compile(
    r"\b(?:Articles?|Art\.?)\s*(\d+[A-Za-z]?)\b(?:\s+of\s+(?:the\s+)?Constitution(?:\s+of\s+India)?)?",
    re.I,
)

# "u/s 438 Cr.P.C." / "Section 438 of the Code of Criminal Procedure" / "S. 420 IPC"
_SINGLE_RE = re.compile(
    rf"(?:u/?s|u\.s\.|under\s+sections?|sections?|sec\.?|ss\.?|s\.?)\s*"
    rf"({_NUM})"
    rf"(?:\s*(?:of\s+(?:the\s+)?)?({_ACT_PHRASE}))?",
    re.I,
)

# "438 Cr.P.C." / "498-A IPC" / "138 of the N.I. Act"
_BARE_NUM_ACT_RE = re.compile(
    rf"\b({_NUM})\s+(?:of\s+(?:the\s+)?)?({_ACT_PHRASE})\b",
    re.I,
)

# "Sections 323, 324 and 506 IPC"
_LIST_RE = re.compile(
    rf"(?:u/?s|under\s+sections?|sections?|sec\.?|ss\.?)\s+"
    rf"({_NUM}(?:\s*,\s*{_NUM})*(?:\s*(?:and|&)\s*{_NUM})?)"
    rf"(?:\s*(?:of\s+(?:the\s+)?)?({_ACT_PHRASE}))?",
    re.I,
)


def _roman_or_int(token: str) -> str:
    t = token.strip().lower()
    if t.isdigit():
        return str(int(t))
    if t in _ROMAN:
        return str(_ROMAN[t])
    return t


def _norm_act_phrase(phrase: str) -> str | None:
    raw = re.sub(r"\s+", " ", phrase.strip().lower())
    raw = raw.replace(".", "")
    slug = normalize_act(raw)
    if slug in {
        "constitution",
        "ipc",
        "bns",
        "crpc",
        "bnss",
        "iea",
        "bsa",
        "cpc",
        "ni_act",
        "limitation_act",
        "arbitration_act",
        "commercial_courts_act",
    }:
        return slug
    if raw in ACT_ALIASES:
        return ACT_ALIASES[raw]
    collapsed = raw.replace(" ", "")
    if collapsed in ACT_ALIASES:
        return ACT_ALIASES[collapsed]
    return None


def _split_number_list(blob: str) -> list[str]:
    parts = re.split(r"\s*,\s*|\s+and\s+|\s+&\s+", blob.strip())
    return [normalize_number(p) for p in parts if p.strip()]


def extract_provisions(text: str) -> list[str]:
    """Return unique provision IDs in left-to-right order of first appearance."""
    if not text:
        return []
    found: list[str] = []
    occupied: list[tuple[int, int]] = []

    def free(start: int, end: int) -> bool:
        for a, b in occupied:
            if not (end <= a or start >= b):
                return False
        return True

    def claim(start: int, end: int) -> bool:
        if not free(start, end):
            return False
        occupied.append((start, end))
        return True

    def add_pid(pid: str) -> None:
        if pid and ":" in pid and pid not in found:
            found.append(pid)

    for m in _ORDER_RE.finditer(text):
        if claim(m.start(), m.end()):
            order = _roman_or_int(m.group(1))
            rule = normalize_number(m.group(2))
            add_pid(f"cpc:o{order}r{rule}")

    for m in _ART_RE.finditer(text):
        if claim(m.start(), m.end()):
            add_pid(f"constitution:{normalize_number(m.group(1))}")

    for m in _LIST_RE.finditer(text):
        act = _norm_act_phrase(m.group(2) or "")
        nums = _split_number_list(m.group(1))
        if not act or len(nums) < 2:
            continue
        if claim(m.start(), m.end()):
            for num in nums:
                add_pid(f"{act}:{num}")

    for m in _SINGLE_RE.finditer(text):
        act = _norm_act_phrase(m.group(2) or "")
        if not act:
            continue
        if claim(m.start(), m.end()):
            add_pid(f"{act}:{normalize_number(m.group(1))}")

    for m in _BARE_NUM_ACT_RE.finditer(text):
        act = _norm_act_phrase(m.group(2) or "")
        if not act:
            continue
        if claim(m.start(), m.end()):
            add_pid(f"{act}:{normalize_number(m.group(1))}")

    return found
