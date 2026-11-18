"""Explainable precedent similarity scoring."""

from app.services.scoring.similarity import (
    WEIGHTS,
    PrecedentText,
    SimilarityResult,
    extract_provisions,
    score_precedents,
)

__all__ = ["WEIGHTS", "PrecedentText", "SimilarityResult", "extract_provisions", "score_precedents"]
