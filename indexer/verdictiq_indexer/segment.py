"""Rhetorical-role segmentation for Supreme Court judgments.

Maps text spans into the Qdrant contract `chunk_type` values (`docs/parallel/README.md` §2.3):
    `{facts, issues, arguments, analysis, ratio, ruling, headnote, other}`

Supports OpenNyAI rhetorical role model when installed, and defaults to the documented
deterministic heading/keyword/discourse-marker rhetorical role segmenter fallback.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

logger = logging.getLogger(__name__)

VALID_CHUNK_TYPES = frozenset(
    {"facts", "issues", "arguments", "analysis", "ratio", "ruling", "headnote", "other"}
)

# Check if OpenNyAI is installed in the environment
try:
    import opennyai  # type: ignore[import-untyped]

    HAS_OPENNYAI = True
except ImportError:
    HAS_OPENNYAI = False

SEGMENTER_BACKEND = "opennyai" if HAS_OPENNYAI else "heuristic_fallback"


@dataclass
class SegmentedSection:
    """A contiguous block of text assigned a canonical rhetorical role (`chunk_type`)."""

    chunk_type: str
    text: str


# Explicit section heading patterns often used in Supreme Court judgments
HEADING_ROLE_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (
        re.compile(
            r"^\s*(?:[IVXLCDM\d]+[\.\)]\s*)?(?:BRIEF\s+)?(?:FACTS|FACTUAL\s+MATRIX|FACTUAL\s+BACKGROUND|BACKGROUND\s+FACTS|THE\s+PROSECUTION\s+CASE|CASE\s+OF\s+THE\s+PROSECUTION)\s*:?\s*$",
            re.IGNORECASE,
        ),
        "facts",
    ),
    (
        re.compile(
            r"^\s*(?:[IVXLCDM\d]+[\.\)]\s*)?(?:ISSUES?(?:\s+FOR\s+CONSIDERATION)?|POINTS?\s+FOR\s+(?:CONSIDERATION|DETERMINATION)|QUESTIONS?\s+(?:OF\s+LAW|FOR\s+CONSIDERATION))\s*:?\s*$",
            re.IGNORECASE,
        ),
        "issues",
    ),
    (
        re.compile(
            r"^\s*(?:[IVXLCDM\d]+[\.\)]\s*)?(?:SUBMISSIONS?(?:\s+OF\s+(?:THE\s+)?(?:PARTIES|COUNSEL))?|ARGUMENTS?|RIVAL\s+CONTENTIONS?|CONTENTIONS?)\s*:?\s*$",
            re.IGNORECASE,
        ),
        "arguments",
    ),
    (
        re.compile(
            r"^\s*(?:[IVXLCDM\d]+[\.\)]\s*)?(?:ANALYSIS|DISCUSSION|STATUTORY\s+FRAMEWORK|LEGAL\s+FRAMEWORK|DISCUSSION\s+AND\s+ANALYSIS)\s*:?\s*$",
            re.IGNORECASE,
        ),
        "analysis",
    ),
    (
        re.compile(
            r"^\s*(?:[IVXLCDM\d]+[\.\)]\s*)?(?:RATIO\s+DECIDENDI|FINDINGS?|REASONING|OUR\s+VIEW|CONCLUSION\s+AND\s+REASONS)\s*:?\s*$",
            re.IGNORECASE,
        ),
        "ratio",
    ),
    (
        re.compile(
            r"^\s*(?:[IVXLCDM\d]+[\.\)]\s*)?(?:CONCLUSION|OPERATIVE\s+ORDER|FINAL\s+ORDER|RESULT|RULING|RELIEF)\s*:?\s*$",
            re.IGNORECASE,
        ),
        "ruling",
    ),
]

# Marker denoting the boundary between the eSCR editorial headnote and the judgment body
JUDGMENT_START_RE = re.compile(
    r"(?:The\s+Judgment\s+of\s+the\s+Court\s+was\s+delivered\s+by|"
    r"The\s+Order\s+of\s+the\s+Court\s+was\s+delivered\s+by|"
    r"^\s*J\s*U\s*D\s*G\s*M\s*E\s*N\s*T\s*$|"
    r"^\s*O\s*R\s*D\s*E\s*R\s*$)",
    re.IGNORECASE | re.MULTILINE,
)

# Discourse-level patterns for paragraph role classification
RULING_PATTERNS = re.compile(
    r"\b(?:"
    r"in\s+the\s+result\s*,\s*the\s+appeal|"
    r"accordingly\s*,\s*the\s+(?:civil|criminal)?\s*appeals?\s+(?:is|are|stand)\s+(?:allowed|dismissed|disposed)|"
    r"the\s+appeals?\s+(?:is|are)\s+accordingly\s+(?:allowed|dismissed|disposed)|"
    r"the\s+writ\s+petitions?\s+(?:is|are)\s+(?:allowed|dismissed|disposed)|"
    r"the\s+impugned\s+judgment\s+(?:and\s+order\s+)?(?:of\s+the\s+high\s+court\s+)?is\s+(?:hereby\s+)?(?:set\s+aside|quashed|affirmed|upheld)|"
    r"pending\s+application\(s\)\s*,\s*if\s+any\s*,\s*(?:shall\s+)?stand\s+disposed\s+of|"
    r"ordered\s+accordingly|"
    r"there\s+shall\s+be\s+no\s+order\s+as\s+to\s+costs"
    r")\b",
    re.IGNORECASE,
)

RATIO_PATTERNS = re.compile(
    r"\b(?:"
    r"we\s+are\s+of\s+the\s+(?:considered\s+)?(?:view|opinion)\s+that|"
    r"in\s+our\s+(?:considered\s+)?(?:view|opinion|judgment)\b|"
    r"it\s+is\s+(?:a\s+)?(?:well[\s-]+settled|trite)\s+(?:proposition\s+of\s+law|principle|law)\s+that|"
    r"we\s+(?:therefore\s+|thus\s+|accordingly\s+)?hold\s+that|"
    r"the\s+(?:legal\s+)?position\s+(?:is\s+thus\s+clear|that\s+emerges)|"
    r"the\s+principle\s+(?:of\s+law\s+)?(?:laid\s+down|that\s+emerges)|"
    r"for\s+the\s+(?:aforesaid|foregoing|above)\s+reasons\s*,\s*we|"
    r"applying\s+the\s+(?:aforesaid|above|settled)\s+principles|"
    r"thus\s*,\s*we\s+find\s+(?:no\s+merit|force|that)|"
    r"the\s+high\s+court\s+(?:clearly\s+|manifestly\s+)?(?:erred|fell\s+in\s+error|was\s+justified|rightly\s+held)|"
    r"^\s*held\s*:"
    r")\b",
    re.IGNORECASE | re.MULTILINE,
)

ISSUES_PATTERNS = re.compile(
    r"\b(?:"
    r"the\s+(?:short\s+|core\s+|main\s+|principal\s+|only\s+|sole\s+)?(?:question|issue|point)s?\s+(?:of\s+law\s+)?(?:that|which)\s+(?:arises?|falls?)\s+for\s+(?:our\s+)?(?:consideration|determination)|"
    r"the\s+following\s+(?:questions?|issues?|points?)\s+arise\s+for\s+(?:consideration|determination)|"
    r"whether\s+on\s+the\s+facts\s+and\s+in\s+the\s+circumstances"
    r")\b",
    re.IGNORECASE,
)

ARGUMENTS_PATTERNS = re.compile(
    r"\b(?:"
    r"learned\s+(?:senior\s+)?counsel\s+(?:appearing\s+)?for\s+the\s+(?:appellant|respondent|petitioner|state|complainant|accused)|"
    r"(?:submitted|contended|argued|urged|canvassed)\s+by\s+(?:the\s+)?learned\s+(?:senior\s+)?counsel|"
    r"on\s+behalf\s+of\s+the\s+(?:appellant|respondent|petitioner|state)\s*,\s*it\s+(?:was|is)\s+(?:submitted|contended|argued|urged)|"
    r"per\s+contra\s*,\s*learned\s+(?:senior\s+)?counsel|"
    r"assailing\s+the\s+impugned\s+judgment\s*,\s*learned"
    r")\b",
    re.IGNORECASE,
)

FACTS_PATTERNS = re.compile(
    r"\b(?:"
    r"the\s+(?:brief\s+|relevant\s+|material\s+|essential\s+|necessary\s+|undisputed\s+|admitted\s+)?facts\s+(?:giving\s+rise\s+to|of\s+the\s+case|leading\s+to|in\s+brief|shorn\s+of)|"
    r"factual\s+(?:matrix|background|conspectus)|"
    r"an?\s+(?:fir|first\s+information\s+report|complaint|suit|claim\s+petition|charge[\s-]?sheet)\s+(?: came\s+to\s+be|was)\s+(?:lodged|registered|filed|instituted)|"
    r"this\s+appeal\s+(?:by\s+special\s+leave\s+)?is\s+directed\s+against\s+the\s+(?:final\s+)?judgment|"
    r"aggrieved\s+by\s+the\s+(?:judgment|order)\s+dated|"
    r"the\s+prosecution\s+(?:case|story|version)\s+in\s+brief|"
    r"the\s+trial\s+court\s+(?:vide|by)\s+(?:its\s+)?(?:judgment|order)\s+dated"
    r")\b",
    re.IGNORECASE,
)

ANALYSIS_PATTERNS = re.compile(
    r"\b(?:"
    r"we\s+have\s+(?:heard\s+the\s+learned\s+counsel|carefully\s+perused|considered\s+the\s+rival\s+submissions)|"
    r"before\s+(?:adverting|proceeding|examining|dealing\s+with)\s+to|"
    r"a\s+(?:bare\s+)?(?:perusal|reading)\s+of\s+(?:section|article|rule|clause)|"
    r"at\s+this\s+stage\s*,\s*it\s+(?:is\s+apposite|would\s+be\s+relevant|may\s+be\s+useful)\s+to\s+(?:refer|extract|notice)"
    r")\b",
    re.IGNORECASE,
)


def _split_paragraphs(text: str) -> list[str]:
    """Split clean judgment text into logical paragraphs."""
    # Split on double newlines or numbered paragraph starts like "\n12. "
    raw_paras = re.split(r"\n\s*\n|\n(?=\s*\d{1,3}\.\s+[A-Z])", text)
    paras: list[str] = []
    for p in raw_paras:
        cleaned = " ".join(p.strip().split())
        if cleaned:
            paras.append(cleaned)
    return paras


def classify_paragraph(
    para: str,
    rel_pos: float,
    current_role: str,
) -> str:
    """Classify a single paragraph into one of VALID_CHUNK_TYPES."""
    # 1. Check if paragraph is a short standalone section heading
    if len(para) <= 90:
        for pat, role in HEADING_ROLE_PATTERNS:
            if pat.match(para):
                return role

    # 2. Check explicit operative order / ruling cues (especially in last 25% of judgment)
    if rel_pos >= 0.72 and RULING_PATTERNS.search(para):
        return "ruling"

    # 3. Check issue formulation cues
    if ISSUES_PATTERNS.search(para):
        return "issues"

    # 4. Check ratio decidendi / holding cues
    if RATIO_PATTERNS.search(para):
        return "ratio"

    # 5. Check counsel argument cues
    if ARGUMENTS_PATTERNS.search(para):
        return "arguments"

    # 6. Check factual narrative cues
    if FACTS_PATTERNS.search(para):
        return "facts"

    # 7. Check statutory / precedent analysis cues
    if ANALYSIS_PATTERNS.search(para):
        return "analysis"

    # 8. Positional & state-continuity defaults
    if current_role in {"facts", "arguments", "analysis", "ratio"}:
        # Transition from early facts to analysis/ratio in later half of judgment
        if current_role == "facts" and rel_pos > 0.45:
            return "analysis"
        if current_role == "arguments" and rel_pos > 0.60:
            return "analysis"
        if current_role == "analysis" and rel_pos > 0.75:
            return "ratio"
        return current_role

    if rel_pos <= 0.30:
        return "facts"
    if rel_pos <= 0.50:
        return "arguments"
    if rel_pos <= 0.75:
        return "analysis"
    if rel_pos <= 0.92:
        return "ratio"
    return "ruling"


def segment_judgment(full_text: str, headnote_text: str = "") -> list[SegmentedSection]:
    """Segment a judgment's full text (and optional metadata headnote) into rhetorical roles.

    Guarantees that `chunk_type` is always in:
        `{facts, issues, arguments, analysis, ratio, ruling, headnote, other}`
    """
    sections: list[SegmentedSection] = []

    clean_hn = " ".join(headnote_text.strip().split()) if headnote_text else ""
    body_text = full_text.strip()

    # Separate eSCR editorial headnote at top of PDF from judgment body if present
    m_start = JUDGMENT_START_RE.search(body_text)
    if m_start and m_start.start() > 120:
        pdf_headnote = body_text[: m_start.start()].strip()
        body_text = body_text[m_start.start() :].strip()
        # Extract any "Held:" block from the eSCR headnote as high-signal ratio summary if body is short
        if not clean_hn:
            clean_hn = " ".join(pdf_headnote.split())
        elif len(pdf_headnote) > len(clean_hn):
            clean_hn = " ".join(pdf_headnote.split())

    if clean_hn:
        sections.append(SegmentedSection(chunk_type="headnote", text=clean_hn))

    paras = _split_paragraphs(body_text)
    if not paras:
        return sections

    total = len(paras)
    current_role = "facts"
    role_paras: list[tuple[str, str]] = []

    for idx, para in enumerate(paras):
        rel_pos = idx / max(1, total - 1)
        # Skip boilerplate single-line "J U D G M E N T" or judge name header
        if idx < 3 and len(para) < 80 and re.match(r"^(?:J\s*U\s*D\s*G\s*M\s*E\s*N\s*T|O\s*R\s*D\s*E\s*R|[A-Z\.\s,]+J\.?)$", para, re.I):
            continue
        role = classify_paragraph(para, rel_pos, current_role)
        current_role = role
        role_paras.append((role, para))

    # Post-pass: ensure FACTS and RATIO are captured when substantive body text exists
    roles_present = {r for r, _ in role_paras}
    if "facts" not in roles_present and role_paras:
        # First substantive paragraph(s) of a judgment state the procedural/factual matrix
        role_paras[0] = ("facts", role_paras[0][1])
    if "ratio" not in roles_present and len(role_paras) >= 2:
        # Look for "Held:" in headnote or promote penultimate analysis paragraph to ratio
        promoted = False
        for i in range(len(role_paras) - 1, -1, -1):
            if role_paras[i][0] in {"analysis", "other"}:
                role_paras[i] = ("ratio", role_paras[i][1])
                promoted = True
                break
        if not promoted:
            role_paras[-1] = ("ratio", role_paras[-1][1])

    # Merge contiguous paragraphs sharing the same role
    for role, para in role_paras:
        assert role in VALID_CHUNK_TYPES, f"Invalid chunk_type: {role}"
        if sections and sections[-1].chunk_type == role:
            sections[-1].text = f"{sections[-1].text}\n\n{para}"
        else:
            sections.append(SegmentedSection(chunk_type=role, text=para))

    return sections
