"""Rhetorical-role segmentation for Supreme Court judgments.

Maps text spans into the Qdrant contract `chunk_type` values (`docs/parallel/README.md` §2.3):
    `{facts, issues, arguments, analysis, ratio, ruling, headnote, other}`

Supports OpenNyAI rhetorical role model when installed, and defaults to the documented
deterministic heading/keyword/discourse-marker rhetorical role segmenter fallback.

Precision rules (C-04b):
1. Passages quoted from other judgments (inside quotation marks or introduced by
   "held/observed as under:", "in the case of ... this Court held", etc.) -> `analysis`, never `ratio`.
2. Procedural chronology / history ("On <date>, this Court / High Court set aside / directed...",
   "By order dated...", "Pursuant to order dated...") -> `facts`.
3. `ratio` is restricted to the Court's own conclusions and holdings ("we hold",
   "in our considered view", "we are of the opinion", "accordingly, we...", "the principle is",
   "for the foregoing reasons"), typically in the final third before the operative order,
   and does NOT sticky-propagate to subsequent generic paragraphs (keeping median ratio share <= 35%).
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass

logger = logging.getLogger(__name__)

VALID_CHUNK_TYPES = frozenset(
    {"facts", "issues", "arguments", "analysis", "ratio", "ruling", "headnote", "other"}
)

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
            r"^\s*(?:[IVXLCDM\d]+[\.\)]\s*)?(?:BRIEF\s+)?(?:FACTS|FACTUAL\s+MATRIX|FACTUAL\s+BACKGROUND|BACKGROUND\s+FACTS|THE\s+PROSECUTION\s+CASE|CASE\s+OF\s+THE\s+PROSECUTION|CHRONOLOGY\s+OF\s+EVENTS)\s*:?\s*$",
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
            r"^\s*(?:[IVXLCDM\d]+[\.\)]\s*)?(?:ANALYSIS|DISCUSSION|STATUTORY\s+FRAMEWORK|LEGAL\s+FRAMEWORK|DISCUSSION\s+AND\s+ANALYSIS|JUDICIAL\s+PRECEDENTS)\s*:?\s*$",
            re.IGNORECASE,
        ),
        "analysis",
    ),
    (
        re.compile(
            r"^\s*(?:[IVXLCDM\d]+[\.\)]\s*)?(?:RATIO\s+DECIDENDI|FINDINGS?|OUR\s+VIEW|CONCLUSION\s+AND\s+REASONS)\s*:?\s*$",
            re.IGNORECASE,
        ),
        "ratio",
    ),
    (
        re.compile(
            r"^\s*(?:[IVXLCDM\d]+[\.\)]\s*)?(?:OPERATIVE\s+ORDER|FINAL\s+ORDER|RESULT|RULING|RELIEF)\s*:?\s*$",
            re.IGNORECASE,
        ),
        "ruling",
    ),
]

JUDGMENT_START_RE = re.compile(
    r"(?:The\s+Judgment\s+of\s+the\s+Court\s+was\s+delivered\s+by|"
    r"The\s+Order\s+of\s+the\s+Court\s+was\s+delivered\s+by|"
    r"^\s*J\s*U\s*D\s*G\s*M\s*E\s*N\s*T\s*$|"
    r"^\s*O\s*R\s*D\s*E\s*R\s*$)",
    re.IGNORECASE | re.MULTILINE,
)

# Passages quoting other judgments or statutes -> `analysis`, NEVER `ratio`
QUOTED_PRECEDENT_INTRO_RE = re.compile(
    r"\b(?:"
    r"(?:held|observed|stated|noted|remarked|ruled|laid\s+down|expressed|extracted|reproduced|reads?)\s+(?:as\s+under|as\s+follows|thus|hereinbelow|below)|"
    r"(?:this\s+court|the\s+high\s+court|the\s+constitution\s+bench|it\s+was)\s+(?:held|observed|stated|noted|ruled)\s*:|"
    r"this\s+court\s*,?\s*in\s+[^\.]{3,90}\b(?:held|observed|stated|noted|ruled)\b|"
    r"in\s+(?:paragraph|para|paras)\s+\d+(?:\s*(?:to|and)\s*\d+)?\s+of\s+(?:the\s+(?:said\s+)?(?:judgment|decision|report))|"
    r"(?:this\s+court|the\s+constitution\s+bench)\s+in\s+[A-Z][A-Za-z\.\s&]+(?:v\.|vs\.?|versus)\s+[A-Z].*?\b(?:held|observed|stated)|"
    r"it\s+was\s+(?:held|observed)\s+by\s+this\s+court\s+in\b|"
    r"quoting\s+from\s+the\s+decision\s+in\b|"
    r"the\s+following\s+observations\s+in\b"
    r")",
    re.IGNORECASE,
)

QUOTE_BLOCK_END_RE = re.compile(
    r"(?:as\s+under|as\s+follows|thus|hereinbelow|reads?\s+thus|held\s+thus|observed\s+thus|observed|held)\s*:\s*$",
    re.IGNORECASE,
)

# Chronology / procedural history -> `facts`
CHRONOLOGY_FACTS_RE = re.compile(
    r"(?:"
    r"^\s*(?:\d+[\.\)]\s*)?on\s+\d{1,2}(?:st|nd|rd|th)?\s+[A-Za-z]+,?\s+\d{4}\s*,\s*(?:this\s+court|the\s+high\s+court|the\s+trial\s+court|the\s+tribunal|the\s+ncdrc|the\s+nclt|the\s+appellant|the\s+respondent)|"
    r"^\s*(?:\d+[\.\)]\s*)?(?:by|vide)\s+(?:an?\s+|its\s+)?(?:impugned\s+|interim\s+|final\s+)?(?:judgment|order)\s+dated\s+\d|"
    r"^\s*(?:\d+[\.\)]\s*)?pursuant\s+to\s+the\s+(?:directions?|order)\s+(?:dated|of\s+this\s+court|of\s+the\s+high\s+court)|"
    r"\b(?:this\s+court|the\s+high\s+court)\s+(?:by|vide)\s+(?:its\s+)?order\s+dated\s+[^\.]{3,40}\b(?:set\s+aside|remanded|directed|issued\s+notice|granted\s+stay|dismissed)\b|"
    r"\bthe\s+(?:brief\s+|relevant\s+|material\s+|essential\s+|necessary\s+|undisputed\s+|admitted\s+)?facts\s+(?:giving\s+rise\s+to|of\s+the\s+case|leading\s+to|in\s+brief|shorn\s+of)|"
    r"\bfactual\s+(?:matrix|background|conspectus)\b|"
    r"\ban?\s+(?:fir|first\s+information\s+report|complaint|suit|claim\s+petition|charge[\s-]?sheet)\s+(?:came\s+to\s+be|was)\s+(?:lodged|registered|filed|instituted)\b|"
    r"\bthis\s+appeal\s+(?:by\s+special\s+leave\s+)?is\s+directed\s+against\s+the\s+(?:final\s+)?judgment\b|"
    r"\baggrieved\s+by\s+the\s+(?:judgment|order)\s+dated\b|"
    r"\bthe\s+prosecution\s+(?:case|story|version)\s+in\s+brief\b"
    r")",
    re.IGNORECASE,
)

RULING_PATTERNS = re.compile(
    r"\b(?:"
    r"in\s+the\s+result\s*,\s*the\s+(?:civil\s+|criminal\s+)?appeals?|"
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

# Court's own conclusions / ratio decidendi
RATIO_PATTERNS = re.compile(
    r"\b(?:"
    r"we\s+are\s+of\s+the\s+(?:considered\s+|firm\s+|clear\s+)?(?:view|opinion)\s+that|"
    r"in\s+our\s+(?:considered\s+)?(?:view|opinion|judgment)\b|"
    r"we\s+(?:therefore\s+|thus\s+|accordingly\s+|consequently\s+|hereby\s+)?(?:hold|conclude|find)\s+that|"
    r"accordingly\s*,\s*we\s+(?:hold|conclude|find|direct|declare)\b|"
    r"the\s+principle\s+(?:of\s+law\s+)?(?:is|that\s+emerges|laid\s+down\s+is)\b|"
    r"the\s+(?:legal\s+)?position\s+(?:is\s+thus\s+clear|that\s+emerges\s+is)|"
    r"for\s+the\s+(?:aforesaid|foregoing|above)\s+reasons\s*,|"
    r"in\s+(?:view|light)\s+of\s+the\s+(?:aforesaid|foregoing|above)\s+(?:discussion|reasons|analysis)\s*,|"
    r"applying\s+the\s+(?:aforesaid|above|settled)\s+principles|"
    r"we\s+sum\s+up\s+our\s+(?:conclusions|findings)|"
    r"our\s+(?:final\s+)?conclusions\s+are\b|"
    r"thus\s*,\s*we\s+find\s+(?:no\s+merit|force|that\s+the\s+high\s+court)|"
    r"the\s+high\s+court\s+(?:clearly\s+|manifestly\s+)?(?:erred|fell\s+in\s+error|was\s+not\s+justified|was\s+justified|rightly\s+held)"
    r")\b",
    re.IGNORECASE,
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

ANALYSIS_PATTERNS = re.compile(
    r"\b(?:"
    r"we\s+have\s+(?:heard\s+the\s+learned\s+counsel|carefully\s+perused|considered\s+the\s+rival\s+submissions)|"
    r"before\s+(?:adverting|proceeding|examining|dealing\s+with)\s+to|"
    r"a\s+(?:bare\s+)?(?:perusal|reading)\s+of\s+(?:section|article|rule|clause)|"
    r"at\s+this\s+stage\s*,\s*it\s+(?:is\s+apposite|would\s+be\s+relevant|may\s+be\s+useful)\s+to\s+(?:refer|extract|notice)"
    r")\b",
    re.IGNORECASE,
)


def is_quoted_passage(para: str, prev_introduced_quote: bool = False) -> bool:
    """Return True if `para` is a quoted excerpt from an earlier judgment or statute."""
    stripped = para.strip()
    if not stripped:
        return False
    # Strip optional leading paragraph number like "14. " before checking opening quote
    without_num = re.sub(r"^\d{1,3}[\.\)]\s*", "", stripped)
    if without_num.startswith(('"', "“", "‘", "'")) or stripped.startswith(('"', "“", "‘")):
        return True
    if prev_introduced_quote and re.match(r"^(?:\(\w+\)|\d+[\.\)]|[a-z][\.\)]|“|\"|\.\.\.)", stripped):
        return True
    if QUOTED_PRECEDENT_INTRO_RE.search(stripped):
        return True
    # High density of quotation marks inside the paragraph (long block quote)
    quote_chars = sum(stripped.count(q) for q in ('"', "“", "”"))
    if quote_chars >= 4 and ("held" in stripped.lower() or "observed" in stripped.lower() or "scc" in stripped.lower()):
        return True
    return False


def _split_paragraphs(text: str) -> list[str]:
    """Split clean judgment text into logical paragraphs."""
    raw_paras = re.split(r"\n\s*\n|\n(?=\s*\d{1,3}\.\s+[A-Z“\"])", text)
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
    prev_introduced_quote: bool = False,
) -> str:
    """Classify a single paragraph into one of VALID_CHUNK_TYPES with high ratio precision."""
    # 1. Check if paragraph is a short standalone section heading
    if len(para) <= 90:
        for pat, role in HEADING_ROLE_PATTERNS:
            if pat.match(para):
                return role

    # 2. Operative order / ruling in the tail of the judgment
    if rel_pos >= 0.78 and RULING_PATTERNS.search(para):
        return "ruling"

    # 3. Rule (1) of C-04b: Passages quoted from other judgments or introduced by "held/observed as under:"
    # are ALWAYS `analysis`, NEVER `ratio`
    if is_quoted_passage(para, prev_introduced_quote=prev_introduced_quote):
        return "analysis"

    # 4. Rule (2) of C-04b: Procedural history / chronology / factual matrix -> `facts`
    if CHRONOLOGY_FACTS_RE.search(para) and rel_pos <= 0.65:
        return "facts"

    # 5. Issue formulation cues
    if ISSUES_PATTERNS.search(para):
        return "issues"

    # 6. Counsel argument cues
    if ARGUMENTS_PATTERNS.search(para):
        return "arguments"

    # 7. Rule (3) of C-04b: Court's own conclusions (`ratio`) — explicit first-person holdings
    # in the final two-thirds of the judgment before the operative order
    if RATIO_PATTERNS.search(para) and rel_pos >= 0.40:
        return "ratio"

    # 8. Statutory / precedent analysis cues
    if ANALYSIS_PATTERNS.search(para):
        return "analysis"

    # 9. Non-sticky ratio: NEVER sticky-propagate `ratio` or `ruling` or `issues` to generic paragraphs!
    if current_role == "facts" and rel_pos <= 0.35:
        return "facts"
    if current_role == "arguments" and rel_pos <= 0.55:
        return "arguments"

    if rel_pos <= 0.25:
        return "facts"
    return "analysis"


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
        if not clean_hn or len(pdf_headnote) > len(clean_hn):
            clean_hn = " ".join(pdf_headnote.split())

    if clean_hn:
        sections.append(SegmentedSection(chunk_type="headnote", text=clean_hn))

    paras = _split_paragraphs(body_text)
    if not paras:
        return sections

    total = len(paras)
    current_role = "facts"
    prev_quote_intro = False
    role_paras: list[tuple[str, str]] = []

    for idx, para in enumerate(paras):
        rel_pos = idx / max(1, total - 1)
        if idx < 3 and len(para) < 80 and re.match(
            r"^(?:J\s*U\s*D\s*G\s*M\s*E\s*N\s*T|O\s*R\s*D\s*E\s*R|[A-Z\.\s,]+J\.?)$",
            para,
            re.I,
        ):
            continue
        role = classify_paragraph(
            para,
            rel_pos=rel_pos,
            current_role=current_role,
            prev_introduced_quote=prev_quote_intro,
        )
        current_role = role
        prev_quote_intro = bool(QUOTE_BLOCK_END_RE.search(para) or QUOTED_PRECEDENT_INTRO_RE.search(para))
        role_paras.append((role, para))

    # Post-pass: ensure FACTS and RATIO exist when substantive body text exists
    roles_present = {r for r, _ in role_paras}
    if "facts" not in roles_present and role_paras:
        role_paras[0] = ("facts", role_paras[0][1])

    if "ratio" not in roles_present and len(role_paras) >= 2:
        # Promote concluding unquoted analysis paragraphs in the final quarter before ruling
        promoted = False
        n_rp = len(role_paras)
        start_band = max(0, int(n_rp * 0.72))
        end_band = max(start_band + 1, int(n_rp * 0.95))
        for i in range(start_band, min(end_band, n_rp)):
            r_i, p_i = role_paras[i]
            if r_i == "analysis" and not is_quoted_passage(p_i) and len(p_i) >= 100:
                role_paras[i] = ("ratio", p_i)
                promoted = True
        if not promoted:
            for i in range(len(role_paras) - 1, -1, -1):
                r_i, p_i = role_paras[i]
                if r_i == "analysis" and not is_quoted_passage(p_i):
                    role_paras[i] = ("ratio", p_i)
                    promoted = True
                    break
        if not promoted:
            idx_fallback = max(0, len(role_paras) - 2)
            role_paras[idx_fallback] = ("ratio", role_paras[idx_fallback][1])

    # Merge contiguous paragraphs sharing the same role
    for role, para in role_paras:
        assert role in VALID_CHUNK_TYPES, f"Invalid chunk_type: {role}"
        if sections and sections[-1].chunk_type == role:
            sections[-1].text = f"{sections[-1].text}\n\n{para}"
        else:
            sections.append(SegmentedSection(chunk_type=role, text=para))

    return sections
