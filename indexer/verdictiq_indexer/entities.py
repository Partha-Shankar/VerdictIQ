"""Legal entity extraction and statutory provision normalizer for Supreme Court judgments.

Follows `docs/parallel/README.md` §2.1 & §2.3:
- Canonical act slugs:
    `constitution, ipc, bns, crpc, bnss, iea, bsa, cpc, ni_act,
     limitation_act, arbitration_act, commercial_courts_act`
- Provision IDs:
    `"<act>:<number>"` lowercase, no spaces, keeping sub-section letters
    (e.g. `ipc:302`, `ipc:498a`, `bns:103`, `crpc:438`, `bnss:482`, `constitution:21`,
     `ni_act:138`, `cpc:o7r1`, `cpc:s9`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

CANONICAL_ACT_SLUGS = frozenset(
    {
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
    }
)

VALID_DISPOSALS = frozenset({"allowed", "dismissed", "partly_allowed", "unknown"})

# Roman numeral helper for CPC Orders (Order I .. Order LI)
ROMAN_VALUES = {"I": 1, "V": 5, "X": 10, "L": 50, "C": 100}


def roman_to_int(token: str) -> int | None:
    """Convert a Roman numeral (e.g. 'VII', 'XXXIX') or integer string to int."""
    token = token.strip().upper()
    if token.isdigit():
        return int(token)
    if not token or any(ch not in ROMAN_VALUES for ch in token):
        return None
    total = 0
    prev = 0
    for ch in reversed(token):
        val = ROMAN_VALUES[ch]
        if val < prev:
            total -= val
        else:
            total += val
            prev = val
    return total if total > 0 else None


# Ordered act alias patterns -> canonical act slug
ACT_ALIAS_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            r"\b(?:constitution\s+of\s+india|indian\s+constitution|const\.?\s+of\s+india)\b",
            re.IGNORECASE,
        ),
        "constitution",
    ),
    (
        re.compile(
            r"\b(?:bharatiya\s+nagarik\s+suraksha\s+sanhita(?:\s*,\s*2023)?|b\.?n\.?s\.?s\.?)\b",
            re.IGNORECASE,
        ),
        "bnss",
    ),
    (
        re.compile(
            r"\b(?:bharatiya\s+nyaya\s+sanhita(?:\s*,\s*2023)?|b\.?n\.?s\.?)\b",
            re.IGNORECASE,
        ),
        "bns",
    ),
    (
        re.compile(
            r"\b(?:bharatiya\s+sakshya\s+adhiniyam(?:\s*,\s*2023)?|b\.?s\.?a\.?)\b",
            re.IGNORECASE,
        ),
        "bsa",
    ),
    (
        re.compile(
            r"\b(?:code\s+of\s+criminal\s+procedure(?:\s*,\s*1973)?|criminal\s+procedure\s+code(?:\s*,\s*1973)?|cr\.?\s*p\.?\s*c\.?)\b",
            re.IGNORECASE,
        ),
        "crpc",
    ),
    (
        re.compile(
            r"\b(?:code\s+of\s+civil\s+procedure(?:\s*,\s*1908)?|civil\s+procedure\s+code(?:\s*,\s*1908)?|c\.?\s*p\.?\s*c\.?)\b",
            re.IGNORECASE,
        ),
        "cpc",
    ),
    (
        re.compile(
            r"\b(?:indian\s+penal\s+code(?:\s*,\s*1860)?|penal\s+code(?:\s*,\s*1860)?|i\.?\s*p\.?\s*c\.?)\b",
            re.IGNORECASE,
        ),
        "ipc",
    ),
    (
        re.compile(
            r"\b(?:indian\s+evidence\s+act(?:\s*,\s*1872)?|evidence\s+act(?:\s*,\s*1872)?|i\.?\s*e\.?\s*a\.?)\b",
            re.IGNORECASE,
        ),
        "iea",
    ),
    (
        re.compile(
            r"\b(?:negotiable\s+instruments\s+act(?:\s*,\s*1881)?|n\.?\s*i\.?\s+act)\b",
            re.IGNORECASE,
        ),
        "ni_act",
    ),
    (
        re.compile(
            r"\b(?:limitation\s+act(?:\s*,\s*1963)?)\b",
            re.IGNORECASE,
        ),
        "limitation_act",
    ),
    (
        re.compile(
            r"\b(?:arbitration\s+and\s+conciliation\s+act(?:\s*,\s*1996)?|arbitration\s+act(?:\s*,\s*1996)?|a\s*&\s*c\s+act)\b",
            re.IGNORECASE,
        ),
        "arbitration_act",
    ),
    (
        re.compile(
            r"\b(?:commercial\s+courts\s+act(?:\s*,\s*2015)?)\b",
            re.IGNORECASE,
        ),
        "commercial_courts_act",
    ),
]


def resolve_act_slug(act_text: str) -> str | None:
    """Resolve an act name or abbreviation into one of CANONICAL_ACT_SLUGS."""
    cleaned = act_text.strip().lower()
    if cleaned in CANONICAL_ACT_SLUGS:
        return cleaned
    for pat, slug in ACT_ALIAS_PATTERNS:
        if pat.search(act_text):
            return slug
    return None


def normalize_section_number(raw_num: str, act_slug: str) -> str | None:
    """Normalize a raw section/article number per README §2.1.

    Examples:
        ('302', 'ipc') -> 'ipc:302'
        ('498-A', 'ipc') -> 'ipc:498a'
        ('304-B(1)', 'ipc') -> 'ipc:304b'
        ('41-A', 'crpc') -> 'crpc:41a'
        ('21', 'constitution') -> 'constitution:21'
        ('19(1)(a)', 'constitution') -> 'constitution:19'
        ('9', 'cpc') -> 'cpc:s9'
    """
    s = raw_num.strip()
    if not s:
        return None
    # Remove hyphens between digits and single uppercase letter: "498-A" -> "498A", "120-B" -> "120B", "41-A" -> "41A"
    s = re.sub(r"^(\d+)\s*[-–]\s*([A-Za-z])\b", r"\1\2", s)
    # Extract base number + attached uppercase sub-section letter (before parenthesized clauses like (1)(a))
    m = re.match(r"^(\d+[A-Za-z]?)", s)
    if not m:
        return None
    base = m.group(1).lower()
    if act_slug == "cpc":
        return f"cpc:s{base}"
    return f"{act_slug}:{base}"


def _extract_number_tokens(num_blob: str) -> list[str]:
    """Extract individual section/article number tokens from a list expression.

    Handles expressions like:
        '498-A, 304-B and 34' -> ['498A', '304B', '34']
        '302/34' -> ['302', '34']
        '420 r/w 120-B' -> ['420', '120B']
        '138 read with Section 141' -> ['138', '141']
        '14, 19(1)(a) and 21' -> ['14', '19', '21']
    """
    # Collapse hyphens between number and letter ("498-A" -> "498A")
    cleaned = re.sub(r"(\d+)\s*[-–]\s*([A-Za-z])\b", r"\1\2", num_blob)
    # Strip parenthesized sub-clauses like "(1)(a)" or "(6)" so we don't treat "(1)" as section 1
    cleaned = re.sub(r"\(\s*[0-9A-Za-z]+\s*\)", "", cleaned)
    return re.findall(r"\b(\d{1,3}[A-Za-z]?)\b", cleaned)


# Pattern for CPC Order X Rule Y
CPC_ORDER_RULE_RE = re.compile(
    r"\b(?:Order|O\.?)\s+([IVXLCDM]+|\d{1,2})\s*(?:,\s*)?(?:Rules?|R\.?|Rr\.?)\s+"
    r"(\d{1,2}[A-Za-z]?(?:\s*(?:,|and|&|to|/)\s*\d{1,2}[A-Za-z]?)*)"
    r"(?:\s+(?:of\s+(?:the\s+)?)?(?:Code\s+of\s+Civil\s+Procedure(?:\s*,\s*1908)?|C\.?\s*P\.?\s*C\.?))?",
    re.IGNORECASE,
)

# Combined regex for Act names in text
ACT_UNION_PATTERN = (
    r"(?:"
    r"Constitution\s+of\s+India|Indian\s+Constitution|"
    r"Bharatiya\s+Nagarik\s+Suraksha\s+Sanhita(?:\s*,\s*2023)?|B\.?N\.?S\.?S\.?|"
    r"Bharatiya\s+Nyaya\s+Sanhita(?:\s*,\s*2023)?|B\.?N\.?S\.?|"
    r"Bharatiya\s+Sakshya\s+Adhiniyam(?:\s*,\s*2023)?|B\.?S\.?A\.?|"
    r"Code\s+of\s+Criminal\s+Procedure(?:\s*,\s*1973)?|Criminal\s+Procedure\s+Code(?:\s*,\s*1973)?|Cr\.?\s*P\.?\s*C\.?|"
    r"Code\s+of\s+Civil\s+Procedure(?:\s*,\s*1908)?|Civil\s+Procedure\s+Code(?:\s*,\s*1908)?|C\.?\s*P\.?\s*C\.?|"
    r"Indian\s+Penal\s+Code(?:\s*,\s*1860)?|Penal\s+Code(?:\s*,\s*1860)?|I\.?\s*P\.?\s*C\.?|"
    r"Indian\s+Evidence\s+Act(?:\s*,\s*1872)?|Evidence\s+Act(?:\s*,\s*1872)?|I\.?\s*E\.?\s*A\.?|"
    r"Negotiable\s+Instruments\s+Act(?:\s*,\s*1881)?|N\.?\s*I\.?\s+Act|"
    r"Limitation\s+Act(?:\s*,\s*1963)?|"
    r"Arbitration\s+and\s+Conciliation\s+Act(?:\s*,\s*1996)?|Arbitration\s+Act(?:\s*,\s*1996)?|A\s*&\s*C\s+Act|"
    r"Commercial\s+Courts\s+Act(?:\s*,\s*2015)?"
    r")"
)

# 1. Section(s)/Article(s) BEFORE Act: e.g. "Sections 498-A and 304-B of the IPC", "u/s 438 Cr.P.C."
SECTION_BEFORE_ACT_RE = re.compile(
    r"(?:\b(?:under\s+)?(?:Sections?|Secs?\.?|ss?\.?|Articles?|Arts?\.?)|u/ss?\.?)\s*"
    r"(\d{1,3}(?:\s*[-–]\s*[A-Za-z]\b|[A-Za-z]\b)?(?:\([0-9A-Za-z]+\))*"
    r"(?:\s*(?:,|/|\band\b|\bor\b|\br/?w\.?(?=\s)|\bread\s+with\b)"
    r"\s*(?:(?:Sections?|Secs?\.?|ss?\.?|Articles?|Arts?\.?)\s*)?"
    r"\d{1,3}(?:\s*[-–]\s*[A-Za-z]\b|[A-Za-z]\b)?(?:\([0-9A-Za-z]+\))*)*)"
    r"\s*(?:of\s+(?:the\s+)?|,?\s+)"
    rf"({ACT_UNION_PATTERN})",
    re.IGNORECASE,
)

# 2. eSCR Headnote style — Act BEFORE Section(s)/Article(s): e.g. "Code of Criminal Procedure, 1973: s. 482"
ACT_BEFORE_SECTION_RE = re.compile(
    rf"({ACT_UNION_PATTERN})"
    r"\s*(?:[-–—,:]+\s*|\s+)"
    r"(?:Sections?|Secs?\.?|ss?\.?|Articles?|Arts?\.?)\s*"
    r"(\d{1,3}(?:\s*[-–]\s*[A-Za-z]\b|[A-Za-z]\b)?(?:\([0-9A-Za-z]+\))*"
    r"(?:\s*(?:,|/|\band\b|\bor\b|\br/?w\.?(?=\s)|\bread\s+with\b)"
    r"\s*(?:(?:Sections?|Secs?\.?|ss?\.?|Articles?|Arts?\.?)\s*)?"
    r"\d{1,3}(?:\s*[-–]\s*[A-Za-z]\b|[A-Za-z]\b)?(?:\([0-9A-Za-z]+\))*)*)",
    re.IGNORECASE,
)

# 3. Standalone Article(s) of the Constitution (when "of the Constitution" is implicit)
STANDALONE_ARTICLE_RE = re.compile(
    r"\b(?:Articles?|Arts?\.?)\s+"
    r"(\d{1,3}[A-Za-z]?(?:\([0-9A-Za-z]+\))*"
    r"(?:\s*(?:,|\band\b|\bor\b|/)\s*\d{1,3}[A-Za-z]?(?:\([0-9A-Za-z]+\))*)*)"
    r"(?!\s+of\s+(?:the\s+)?(?:Limitation|Schedule|Association))",
    re.IGNORECASE,
)


def extract_provisions(text: str) -> list[str]:
    """Extract and normalize statutory provision IDs from legal text per README §2.1.

    Preserves first-seen order and deduplicates.
    """
    if not text:
        return []

    found: list[str] = []
    seen: set[str] = set()

    def _add(pid: str | None) -> None:
        if pid and pid not in seen:
            seen.add(pid)
            found.append(pid)

    # 1. CPC Order X Rule Y
    for m in CPC_ORDER_RULE_RE.finditer(text):
        order_int = roman_to_int(m.group(1))
        if order_int is None:
            continue
        rule_blob = m.group(2)
        for r_tok in _extract_number_tokens(rule_blob):
            _add(f"cpc:o{order_int}r{r_tok.lower()}")

    # 2. Section(s) / Article(s) followed by Act
    for m in SECTION_BEFORE_ACT_RE.finditer(text):
        num_blob, act_raw = m.group(1), m.group(2)
        slug = resolve_act_slug(act_raw)
        if not slug:
            continue
        for tok in _extract_number_tokens(num_blob):
            _add(normalize_section_number(tok, slug))

    # 3. Act followed by Section(s) / Article(s) (eSCR headnote style)
    for m in ACT_BEFORE_SECTION_RE.finditer(text):
        act_raw, num_blob = m.group(1), m.group(2)
        slug = resolve_act_slug(act_raw)
        if not slug:
            continue
        for tok in _extract_number_tokens(num_blob):
            _add(normalize_section_number(tok, slug))

    # 4. Standalone Constitutional Articles (e.g., "Article 21", "Articles 14, 19 and 21")
    for m in STANDALONE_ARTICLE_RE.finditer(text):
        num_blob = m.group(1)
        for tok in _extract_number_tokens(num_blob):
            # Constitutional articles are between 1 and 395 (plus sub-letters like 21A, 300A, 370)
            num_digits = int(re.match(r"^\d+", tok).group(0))  # type: ignore[union-attr]
            if 1 <= num_digits <= 395:
                _add(normalize_section_number(tok, "constitution"))

    return found


# Precedent citation extraction patterns
# Matches e.g. "Arnesh Kumar v. State of Bihar, (2014) 8 SCC 273", "Sushila Aggarwal v. State (NCT of Delhi) [2020] 2 S.C.R. 1"
CASE_WITH_CITATION_RE = re.compile(
    r"\b([A-Z][A-Za-z0-9\.\s&\(\)'/-]{2,65}?\s+(?:v\.|vs\.?|versus)\s+[A-Z][A-Za-z0-9\.\s&\(\)'/-]{2,65}?)"
    r"(?:\s*[,;]\s*|\s+)"
    r"(\(\d{4}\)\s+\d+\s+SCC(?:\s+\([A-Za-z]+\))?\s+\d+|\[\d{4}\]\s+\d+\s+S\.?C\.?R\.?\s+\d+|AIR\s+\d{4}\s+SC\s+\d+|\d{4}\s+INSC\s+\d+)",
)

STANDALONE_REPORTER_RE = re.compile(
    r"\b(\(\d{4}\)\s+\d+\s+SCC(?:\s+\([A-Za-z]+\))?\s+\d+|\[\d{4}\]\s+\d+\s+S\.?C\.?R\.?\s+\d+|AIR\s+\d{4}\s+SC\s+\d+|\d{4}\s+INSC\s+\d+)\b"
)


def extract_precedents_cited(text: str, self_citation: str = "", self_case_id: str = "") -> list[str]:
    """Extract raw precedent citation strings from judgment text."""
    if not text:
        return []

    cited: list[str] = []
    seen: set[str] = set()
    self_cit_norm = " ".join(self_citation.split()).lower()
    self_id_norm = self_case_id.replace("_", " ").lower()

    def _record(raw_str: str) -> None:
        cleaned = " ".join(raw_str.strip(" ,;.").split())
        if not cleaned or len(cleaned) < 8:
            return
        low = cleaned.lower()
        if self_cit_norm and self_cit_norm in low:
            return
        if self_id_norm and self_id_norm in low:
            return
        if low not in seen:
            seen.add(low)
            cited.append(cleaned)

    for m in CASE_WITH_CITATION_RE.finditer(text):
        party = " ".join(m.group(1).split())
        rep = " ".join(m.group(2).split())
        _record(f"{party}, {rep}")

    for m in STANDALONE_REPORTER_RE.finditer(text):
        rep = " ".join(m.group(1).split())
        # Only add standalone reporter citation if not already captured as part of a named case
        if not any(rep.lower() in existing.lower() for existing in cited):
            _record(rep)

    return cited


BENCH_HEADER_RE = re.compile(
    r"\[\s*([A-Z][A-Z\.\s,&]+?(?:CJI|J\.|JJ\.))\s*\]"
)


def extract_judges_from_text(text: str) -> list[str]:
    """Extract bench judges from the top of an eSCR judgment PDF (e.g. `[S. A. BOBDE, CJI, ... JJ.]`)."""
    head = text[:2500]
    m = BENCH_HEADER_RE.search(head)
    if not m:
        return []
    inner = m.group(1)
    # Remove trailing JJ. / J. / CJI designations
    inner = re.sub(r"\b(?:CJI|JJ\.?|J\.?)\b", "", inner)
    parts = re.split(r",|\bAND\b", inner, flags=re.IGNORECASE)
    judges: list[str] = []
    for p in parts:
        j = " ".join(p.replace("*", "").strip(" .,;").split())
        if len(j) >= 3 and j not in judges:
            judges.append(j)
    return judges


def extract_disposal_from_text(text: str, current_disposal: str = "unknown") -> str:
    """Determine disposal ∈ {allowed, dismissed, partly_allowed, unknown} from operative order."""
    if current_disposal in VALID_DISPOSALS and current_disposal != "unknown":
        return current_disposal

    tail = text[-3500:].lower() if text else ""
    if re.search(r"\b(?:partly\s+allowed|allowed\s+in\s+part)\b", tail):
        return "partly_allowed"
    if re.search(r"\b(?:appeals?\s+(?:is|are|stand)\s+(?:accordingly\s+)?dismissed|petitions?\s+(?:is|are)\s+dismissed)\b", tail):
        return "dismissed"
    if re.search(r"\b(?:appeals?\s+(?:is|are|stand)\s+(?:accordingly\s+)?allowed|impugned\s+judgment.*?(?:set\s+aside|quashed))\b", tail):
        return "allowed"
    return "unknown"


@dataclass
class ExtractedEntities:
    """Aggregated legal entities extracted for a judgment."""

    provisions: list[str] = field(default_factory=list)
    precedents_cited: list[str] = field(default_factory=list)
    judges: list[str] = field(default_factory=list)
    bench_size: int = 1
    disposal: str = "unknown"


def extract_case_entities(
    full_text: str,
    headnote_text: str = "",
    meta_judges: list[str] | None = None,
    meta_bench_size: int = 0,
    meta_disposal: str = "unknown",
    self_citation: str = "",
    self_case_id: str = "",
) -> ExtractedEntities:
    """Extract canonical provisions, cited precedents, judges, bench size, and disposal."""
    combined_text = f"{headnote_text}\n\n{full_text}" if headnote_text else full_text
    provisions = extract_provisions(combined_text)
    precedents_cited = extract_precedents_cited(
        combined_text,
        self_citation=self_citation,
        self_case_id=self_case_id,
    )

    judges = list(meta_judges) if meta_judges else []
    if not judges:
        judges = extract_judges_from_text(full_text)
    bench_size = meta_bench_size if meta_bench_size > 0 else max(1, len(judges))
    disposal = extract_disposal_from_text(full_text, current_disposal=meta_disposal)

    return ExtractedEntities(
        provisions=provisions,
        precedents_cited=precedents_cited,
        judges=judges,
        bench_size=bench_size,
        disposal=disposal,
    )
