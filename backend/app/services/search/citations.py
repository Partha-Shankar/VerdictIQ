"""
Recognise the ways lawyers write a case reference, and normalise each to a lookup key.

    neutral citation   2023 INSC 1043 · 2023INSC1043
    SCR (official)     [2023] 16 S.C.R. 872 · 2023 16 SCR 872 · [2002] Supp. 3 S.C.R. 220
    SCC                (2014) 8 SCC 273
    AIR                AIR 1978 SC 597
    case number        Civil Appeal No. 7935/2023 · Crl.A. 1277 of 2014 · SLP (C) No. 123/2020 · W.P.(C) 45/2021
    CNR                ESCR010008242023 (eSCR) or a 16-character eCourts CNR

The same normalisers are used when the Supreme Court catalogue is built (backend/scripts/build_sc_catalogue.py)
and when a query is parsed, so "civil appeal 7935 of 2023" and "C.A. No. 7935/2023" reach the same record.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

RefKind = Literal["neutral", "scr", "scc", "air", "case_number", "cnr"]


@dataclass(frozen=True)
class CaseRef:
    kind: RefKind
    key: str  # normalised lookup key
    display: str  # canonical form for display


@dataclass
class ParsedQuery:
    raw: str
    refs: list[CaseRef] = field(default_factory=list)
    text: str = ""  # the query with recognised references removed (left for keyword search)

    @property
    def has_refs(self) -> bool:
        return bool(self.refs)

    def keys(self, *kinds: RefKind) -> list[str]:
        return [r.key for r in self.refs if not kinds or r.kind in kinds]


# ── Neutral citation ─────────────────────────────────────────────────────────── #
_NEUTRAL = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\s*INSC\s*(\d{1,5})\b", re.IGNORECASE)


def neutral_key(year: int | str, number: int | str) -> str:
    return f"{int(year)}INSC{int(number)}"


# ── SCR: "[2023] 16 S.C.R. 872", "[2002] SUPP. 3 S.C.R. 220", "2023 16 SCR 872" ─── #
_SCR = re.compile(
    r"\[?\s*(19[5-9]\d|20[0-4]\d)\s*\]?\s*(SUPP\.?\s*)?(\d{1,2})\s*S\.?\s*C\.?\s*R\.?\s*(\d{1,4})\b",
    re.IGNORECASE,
)


def scr_key(year: int | str, volume: int | str, page: int | str, supp: bool = False) -> str:
    return f"{int(year)}-{'S' if supp else ''}{int(volume)}-{int(page)}"


def scr_display(year: int | str, volume: int | str, page: int | str, supp: bool = False) -> str:
    return f"[{int(year)}] {'Supp. ' if supp else ''}{int(volume)} S.C.R. {int(page)}"


def parse_scr(text: str) -> tuple[str, str] | None:
    """Key and display form of the first SCR citation in `text` (e.g. the AWS `citation` field)."""
    m = _SCR.search(text or "")
    if not m:
        return None
    year, supp, vol, page = m.group(1), bool(m.group(2)), m.group(3), m.group(4)
    return scr_key(year, vol, page, supp), scr_display(year, vol, page, supp)


# ── SCC / AIR (looked up through Indian Kanoon's `cite:` filter) ─────────────── #
_SCC = re.compile(r"\(\s*(19[5-9]\d|20[0-4]\d)\s*\)\s*(\d{1,2})\s*S\.?\s*C\.?\s*C\.?\s*(\d{1,4})\b", re.IGNORECASE)
_AIR = re.compile(r"\bA\.?\s*I\.?\s*R\.?\s*(19[1-9]\d|20[0-4]\d)\s*(S\.?\s*C\.?|[A-Z][A-Za-z.]{1,12})\s*(\d{1,4})\b")

# ── CNR ─────────────────────────────────────────────────────────────────────── #
_CNR = re.compile(r"\b([A-Z]{4}\d{12})\b")

# ── Case numbers ────────────────────────────────────────────────────────────── #
# (type pattern, key code, generic code or None). Order matters: specific before generic.
_CASE_TYPES: list[tuple[str, str, str | None]] = [
    (r"special\s+leave\s+petition\s*\(\s*(?:civil|c)\s*\)|s\.?\s*l\.?\s*p\.?\s*\(\s*(?:civil|c)\s*\)", "SLPC", "SLP"),
    (r"special\s+leave\s+petition\s*\(\s*(?:criminal|crl\.?|cri\.?)\s*\)|s\.?\s*l\.?\s*p\.?\s*\(\s*(?:criminal|crl\.?|cri\.?)\s*\)", "SLPCRL", "SLP"),
    (r"special\s+leave\s+petition|s\.?\s*l\.?\s*p\.?", "SLP", None),
    (r"writ\s+petition\s*\(\s*(?:civil|c)\s*\)|w\.?\s*p\.?\s*\(\s*(?:civil|c)\s*\)", "WPC", "WP"),
    (r"writ\s+petition\s*\(\s*(?:criminal|crl\.?|cri\.?)\s*\)|w\.?\s*p\.?\s*\(\s*(?:criminal|crl\.?|cri\.?)\s*\)", "WPCRL", "WP"),
    (r"writ\s+petition|w\.?\s*p\.?", "WP", None),
    (r"transfer\s+petition\s*\(\s*(?:civil|c)\s*\)|t\.?\s*p\.?\s*\(\s*(?:civil|c)\s*\)", "TPC", "TP"),
    (r"transfer\s+petition\s*\(\s*(?:criminal|crl\.?|cri\.?)\s*\)|t\.?\s*p\.?\s*\(\s*(?:criminal|crl\.?|cri\.?)\s*\)", "TPCRL", "TP"),
    (r"transfer\s+petition", "TP", None),
    (r"criminal\s+appeal|crl\.?\s*a(?:ppeal)?\.?|cri\.?\s*a\.?", "CRLA", None),
    (r"civil\s+appeal|c\.?\s*a\.?", "CA", None),
    (r"contempt\s+petition(?:\s*\(\s*(?:civil|c|criminal|crl\.?)\s*\))?", "CONTEMPT", None),
    (r"review\s+petition(?:\s*\(\s*(?:civil|c|criminal|crl\.?)\s*\))?|r\.?\s*p\.?", "RP", None),
    (r"curative\s+petition(?:\s*\(\s*(?:civil|c|criminal|crl\.?)\s*\))?", "CURATIVE", None),
    (r"transferred\s+case(?:\s*\(\s*(?:civil|c|criminal|crl\.?)\s*\))?", "TC", None),
    (r"original\s+suit|o\.?\s*s\.?", "OS", None),
    (r"arbitration\s+petition", "ARBP", None),
    (r"election\s+petition", "EP", None),
]
_CASE_NO = re.compile(
    r"(?<![A-Za-z])(?P<type>" + "|".join(f"(?:{p})" for p, _, _ in _CASE_TYPES) + r")"
    r"\s*(?:nos?\.?|numbers?|number)?\s*[:.]?\s*(?P<num>\d{1,6})(?:\s*[-–]\s*\d{1,6})?\s*(?:/|of|\s)\s*(?P<year>(?:19|20)\d{2})\b",
    re.IGNORECASE,
)
_TYPE_RES = [(re.compile(rf"^(?:{p})$", re.IGNORECASE), code, generic) for p, code, generic in _CASE_TYPES]


def _case_type(raw: str) -> tuple[str, str | None] | None:
    t = re.sub(r"\s+", " ", raw.strip())
    for rx, code, generic in _TYPE_RES:
        if rx.match(t):
            return code, generic
    return None


def case_number_keys(text: str) -> list[tuple[str, str]]:
    """All case numbers in `text` as (key, display) pairs. A specific type ("WPC") also yields its generic key ("WP")."""
    out: list[tuple[str, str]] = []
    for m in _CASE_NO.finditer(text or ""):
        kind = _case_type(m.group("type"))
        if not kind:
            continue
        code, generic = kind
        num, year = int(m.group("num")), int(m.group("year"))
        display = f"{m.group('type').strip()} No. {num}/{year}"
        out.append((f"{code}-{num}-{year}", display))
        if generic:
            out.append((f"{generic}-{num}-{year}", display))
    seen: set[str] = set()
    return [(k, d) for k, d in out if not (k in seen or seen.add(k))]


def parse_query(query: str) -> ParsedQuery:
    """Split a search box entry into recognised case references and the remaining keywords."""
    raw = (query or "").strip()
    refs: list[CaseRef] = []
    spans: list[tuple[int, int]] = []

    def add(kind: RefKind, key: str, display: str, span: tuple[int, int]) -> None:
        if all(r.key != key for r in refs):
            refs.append(CaseRef(kind, key, display))
        spans.append(span)

    for m in _NEUTRAL.finditer(raw):
        add("neutral", neutral_key(m.group(1), m.group(2)), f"{int(m.group(1))} INSC {int(m.group(2))}", m.span())
    for m in _SCC.finditer(raw):
        y, v, p = int(m.group(1)), int(m.group(2)), int(m.group(3))
        add("scc", f"{y}-{v}-SCC-{p}", f"({y}) {v} SCC {p}", m.span())
    for m in _SCR.finditer(raw):
        if any(a <= m.start() < b for a, b in spans):
            continue  # already part of an SCC citation
        y, supp, v, p = m.group(1), bool(m.group(2)), m.group(3), m.group(4)
        add("scr", scr_key(y, v, p, supp), scr_display(y, v, p, supp), m.span())
    for m in _AIR.finditer(raw):
        court = re.sub(r"[.\s]", "", m.group(2)).upper()
        y, p = int(m.group(1)), int(m.group(3))
        add("air", f"AIR-{y}-{court}-{p}", f"AIR {y} {court} {p}", m.span())
    for m in _CNR.finditer(raw.upper()):
        add("cnr", m.group(1), m.group(1), m.span())
    for m in _CASE_NO.finditer(raw):
        kind = _case_type(m.group("type"))
        if not kind:
            continue
        code, generic = kind
        num, year = int(m.group("num")), int(m.group("year"))
        display = f"{m.group('type').strip()} No. {num}/{year}"
        add("case_number", f"{code}-{num}-{year}", display, m.span())
        if generic:
            add("case_number", f"{generic}-{num}-{year}", display, m.span())

    text = raw
    for a, b in sorted(spans, reverse=True):
        text = text[:a] + " " + text[b:]
    text = re.sub(r"\s+", " ", text).strip(" ,;.-")
    return ParsedQuery(raw=raw, refs=refs, text=text)


_PARTY_HINT = re.compile(r"\s(v\.?|vs\.?|versus)\s", re.IGNORECASE)


def looks_like_party_names(text: str) -> bool:
    """True for entries such as "Arnesh Kumar v. State of Bihar" (a cause title rather than a topic)."""
    return bool(_PARTY_HINT.search(f" {text} "))


def kanoon_cite_value(ref: CaseRef) -> str | None:
    """The text to put after Indian Kanoon's `cite:` filter for references the SC catalogue cannot hold."""
    if ref.kind == "scc":
        y, v, _, p = ref.key.split("-")
        return f"{y} {v} SCC {p}"
    if ref.kind == "air":
        _, y, court, p = ref.key.split("-")
        return f"AIR {y} {court} {p}"
    if ref.kind == "scr":
        return ref.display
    return None
