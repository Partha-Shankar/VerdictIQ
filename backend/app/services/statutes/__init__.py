"""Offline statute lookup, citation normalizer, and BNS/BNSS/BSA transition engine."""

from app.services.statutes.normalizer import extract_provisions
from app.services.statutes.statute_service import ACT_ALIASES, StatuteService, normalize_act, normalize_number
from app.services.statutes.transition_engine import COMMENCEMENT, which_code_applies

__all__ = [
    "ACT_ALIASES",
    "COMMENCEMENT",
    "StatuteService",
    "extract_provisions",
    "normalize_act",
    "normalize_number",
    "which_code_applies",
]
