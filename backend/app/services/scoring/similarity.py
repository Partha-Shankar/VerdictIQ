"""
Explainable precedent similarity (interim, lexical) — VerdictIQ v3 Phase 0.

Every number is computed from the actual text of the user's facts and the stored
judgment; nothing is invented. Dimensions that cannot be measured return None
(shown as "n/a"), and the composite re-weights over the measured dimensions.

Phase 3 replaces the lexical factual/ratio measures with bge-m3 embeddings over
rhetorical-role chunks (FACTS / RATIO) from the case index; the interface stays.
"""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

WEIGHTS: dict[str, float] = {"factual": 0.25, "statutory": 0.25, "procedural": 0.15, "relief": 0.15, "ratio": 0.20}

_STOP = set(
    """
    the and for that with this from have has had was were are been being not but its his her their them they
    which who whom whose what when where while into onto upon under over than then there here such also any all
    each other some more most very can could would should shall may might must will did does done said same
    court courts case cases learned counsel hon ble honble petitioner petitioners respondent respondents appellant
    appellants accused state order orders judgment judgments para paras page section sections act acts code article
    articles sub clause clauses dated date year years per thereof therein hereby whereas present matter matters
    filed file filing high supreme bench justice judge judges vide namely inter alia viz etc
    """.split()
)
_WORD = re.compile(r"[a-z][a-z0-9]{2,}")


def tokenize(text: str) -> list[str]:
    return [w for w in _WORD.findall((text or "").lower()) if w not in _STOP]


# ── Statutory provisions (interim regex; Lane B's normalizer replaces this at merge) ── #
_ACTS = [
    (r"i\.?\s?p\.?\s?c\.?|indian penal code", "ipc"),
    (r"cr\.?\s?p\.?\s?c\.?|code of criminal procedure", "crpc"),
    (r"b\.?\s?n\.?\s?s\.?\s?s\.?|bharatiya nagarik suraksha sanhita", "bnss"),
    (r"b\.?\s?n\.?\s?s\.?|bharatiya nyaya sanhita", "bns"),
    (r"b\.?\s?s\.?\s?a\.?|bharatiya sakshya adhiniyam", "bsa"),
    (r"evidence act|i\.?\s?e\.?\s?a\.?", "iea"),
    (r"n\.?\s?i\.?\s?act|negotiable instruments act", "ni_act"),
    (r"c\.?\s?p\.?\s?c\.?|code of civil procedure", "cpc"),
    (r"dowry prohibition act", "dowry_act"),
]
_SEC = re.compile(
    r"(?:sections?|secs?\.?|s\.|u/s\.?|under section)\s*"
    r"((?:\d{1,3}[a-z]?(?:\(\d+\))?(?:\s*(?:,|/|and|&)\s*)?)+)"
    r"\s*(?:of\s+(?:the\s+)?)?(" + "|".join(a for a, _ in _ACTS) + r")",
    re.IGNORECASE,
)
_ART = re.compile(r"\barticles?\s+(\d{1,3}[a-z]?)", re.IGNORECASE)


def extract_provisions(text: str) -> set[str]:
    """Return canonical provision IDs like {'ipc:498a', 'crpc:438', 'constitution:21'}."""
    found: set[str] = set()
    for m in _SEC.finditer(text or ""):
        act_raw = m.group(2).lower()
        act = next((slug for pat, slug in _ACTS if re.fullmatch(pat, act_raw, re.IGNORECASE)), None)
        if not act:
            continue
        for num in re.findall(r"\d{1,3}[a-z]?", m.group(1).lower()):
            found.add(f"{act}:{num}")
    for m in _ART.finditer(text or ""):
        found.add(f"constitution:{m.group(1).lower()}")
    return found


# ── Procedural stage & relief classifiers (keyword evidence, reported back) ── #
_STAGES: dict[str, list[str]] = {
    "anticipatory_bail": ["anticipatory bail", "pre-arrest bail", "section 438", "438 cr", "482 bnss", "apprehension of arrest"],
    "regular_bail": ["regular bail", "section 439", "439 cr", "483 bnss", "bail application", "enlarged on bail"],
    "quashing": ["quash", "section 482 cr", "inherent power", "528 bnss"],
    "trial": ["trial court", "framing of charge", "charge sheet", "chargesheet", "conviction", "acquittal"],
    "appeal": ["criminal appeal", "civil appeal", "special leave", "appellate", "revision petition"],
    "writ": ["writ petition", "article 226", "article 32", "mandamus", "certiorari", "habeas corpus"],
    "civil_suit": ["plaint", "civil suit", "decree", "order vii", "injunction suit"],
    "cheque_dishonour": ["section 138", "dishonour of cheque", "cheque bounce", "negotiable instruments"],
}
_BAIL_FAMILY = {"anticipatory_bail", "regular_bail"}

_RELIEFS: dict[str, list[str]] = {
    "bail": ["bail", "release", "interim protection", "no coercive"],
    "quashing": ["quash", "set aside the fir", "quashed"],
    "acquittal": ["acquit", "acquittal"],
    "conviction": ["conviction", "sentence"],
    "compensation": ["compensation", "damages", "maintenance"],
    "injunction": ["injunction", "restrain"],
    "recovery": ["recovery", "decree for", "repayment"],
    "writ_relief": ["mandamus", "certiorari", "habeas corpus", "direction to"],
}


def _classify(text: str, table: dict[str, list[str]]) -> dict[str, list[str]]:
    low = (text or "").lower()
    hits: dict[str, list[str]] = {}
    for label, cues in table.items():
        matched = [c for c in cues if c in low]
        if matched:
            hits[label] = matched
    return hits


def _label_score(user: dict[str, list[str]], prec: dict[str, list[str]], related: set[str] | None = None) -> float | None:
    if not user or not prec:
        return None
    if set(user) & set(prec):
        return 1.0
    if related and (set(user) & related) and (set(prec) & related):
        return 0.5
    return 0.0


# ── Lexical similarity (TF-IDF cosine with IDF over the session's documents) ── #
class _Tfidf:
    def __init__(self, docs: list[list[str]]) -> None:
        n = max(len(docs), 1)
        df: Counter[str] = Counter()
        for d in docs:
            df.update(set(d))
        self.idf = {t: math.log((1 + n) / (1 + c)) + 1.0 for t, c in df.items()}

    def vec(self, tokens: list[str]) -> dict[str, float]:
        tf = Counter(tokens)
        v = {t: (1 + math.log(c)) * self.idf.get(t, 1.0) for t, c in tf.items()}
        norm = math.sqrt(sum(x * x for x in v.values())) or 1.0
        return {t: x / norm for t, x in v.items()}

    @staticmethod
    def cosine(a: dict[str, float], b: dict[str, float]) -> float:
        if len(a) > len(b):
            a, b = b, a
        return sum(x * b.get(t, 0.0) for t, x in a.items())


def _top_shared(a: dict[str, float], b: dict[str, float], k: int = 6) -> list[str]:
    return [t for t, _ in sorted(((t, a[t] * b[t]) for t in a.keys() & b.keys()), key=lambda x: -x[1])[:k]]


def _scale(cos: float) -> float:
    """Map raw lexical cosine (typically 0–0.5 for related legal text) to 0–1 monotonically."""
    return max(0.0, min(1.0, cos / 0.45))


@dataclass
class PrecedentText:
    """Text available for one stored judgment."""

    id: str
    title: str = ""
    body: str = ""          # summary + key paragraphs + why-it-matches
    holding: str = ""       # ratio / holding-like text (summary, why-it-matches, issues)
    court: str = ""


@dataclass
class SimilarityResult:
    scores: dict[str, float | None]
    composite: float  # 0–100
    evidence: dict[str, Any] = field(default_factory=dict)


def calibrate_cosine(cos: float) -> float:
    """
    Map bge-small-en-v1.5 cosine to 0–1. Empirically on Indian SC passages: unrelated ≈ 0.45–0.60,
    same-topic ≈ 0.65–0.80, near-duplicate ≥ 0.85. Linear map of [0.55, 0.85] → [0, 1], clamped.
    """
    return max(0.0, min(1.0, (cos - 0.55) / 0.30))


def score_precedents(
    facts: str,
    issues_text: str,
    analysis_sections: list[str],
    precedents: list[PrecedentText],
    semantic: list[dict[str, float | None] | None] | None = None,
    extra_provisions: list[list[str]] | None = None,
) -> list[SimilarityResult]:
    """
    Score each precedent against the user's facts on the 5 dimensions (0–1 each, or None).

    semantic[i] (optional): {"factual": cos(user facts, precedent FACTS passage),
                             "ratio": cos(user issues, precedent RATIO passage)} from the dense model —
    when given, these replace the lexical measures for that precedent (method "embedding-v1").
    extra_provisions[i] (optional): provision IDs extracted offline by NER for that precedent.
    """
    fact_tokens = tokenize(facts)
    issue_tokens = tokenize(issues_text) or fact_tokens
    docs = [fact_tokens, issue_tokens] + [tokenize(p.body + " " + p.holding) for p in precedents]
    tfidf = _Tfidf(docs)
    v_facts, v_issues = tfidf.vec(fact_tokens), tfidf.vec(issue_tokens)

    user_provs = extract_provisions(facts) | extract_provisions(" ".join(analysis_sections))
    user_stage = _classify(facts + " " + " ".join(analysis_sections), _STAGES)
    user_relief = _classify(facts, _RELIEFS)

    results: list[SimilarityResult] = []
    for i, p in enumerate(precedents):
        full = f"{p.title} {p.body} {p.holding}"
        sem = (semantic[i] if semantic and i < len(semantic) else None) or {}
        v_body, v_hold = tfidf.vec(tokenize(p.body or full)), tfidf.vec(tokenize(p.holding or full))

        factual_cos = tfidf.cosine(v_facts, v_body)
        ratio_cos = tfidf.cosine(v_issues, v_hold)
        prec_provs = extract_provisions(full) | set((extra_provisions[i] if extra_provisions and i < len(extra_provisions) else []) or [])
        # Coverage: what share of the user's provisions this precedent actually deals with.
        statutory = (len(user_provs & prec_provs) / len(user_provs)) if (user_provs and prec_provs) else None
        prec_stage = _classify(full, _STAGES)
        prec_relief = _classify(full, _RELIEFS)

        sem_f, sem_r = sem.get("factual"), sem.get("ratio")
        scores: dict[str, float | None] = {
            "factual": round(calibrate_cosine(sem_f), 3) if sem_f is not None else (round(_scale(factual_cos), 3) if fact_tokens else None),
            "statutory": round(statutory, 3) if statutory is not None else None,
            "procedural": _label_score(user_stage, prec_stage, _BAIL_FAMILY),
            "relief": _label_score(user_relief, prec_relief),
            "ratio": round(calibrate_cosine(sem_r), 3) if sem_r is not None else (round(_scale(ratio_cos), 3) if issue_tokens else None),
        }
        method = "embedding-v1" if (sem_f is not None or sem_r is not None) else "lexical-interim-v1"
        measured = {k: v for k, v in scores.items() if v is not None}
        wsum = sum(WEIGHTS[k] for k in measured)
        composite = round(100 * sum(WEIGHTS[k] * v for k, v in measured.items()) / wsum, 1) if wsum else 0.0

        results.append(
            SimilarityResult(
                scores=scores,
                composite=composite,
                evidence={
                    "method": method,
                    "factualCosine": None if sem_f is None else round(sem_f, 4),
                    "ratioCosine": None if sem_r is None else round(sem_r, 4),
                    "sharedTerms": _top_shared(v_facts, v_body),
                    "sharedProvisions": sorted(user_provs & prec_provs),
                    "userProvisions": sorted(user_provs),
                    "precedentProvisions": sorted(prec_provs)[:12],
                    "userStage": sorted(user_stage),
                    "precedentStage": sorted(prec_stage),
                    "userRelief": sorted(user_relief),
                    "precedentRelief": sorted(prec_relief),
                },
            )
        )
    return results
