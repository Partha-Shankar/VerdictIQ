"""Offline statute lookup (Prompt A). Transition engine is Prompt B."""

from app.services.statutes.statute_service import ACT_ALIASES, StatuteService, normalize_act, normalize_number

__all__ = ["ACT_ALIASES", "StatuteService", "normalize_act", "normalize_number"]
