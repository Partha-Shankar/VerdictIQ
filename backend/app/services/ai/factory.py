"""
AI Provider Factory and FastAPI Dependency Injection Provider.
"""

from __future__ import annotations

from functools import lru_cache

from fastapi import Depends

from app.core.config import Settings, get_settings
from app.services.ai.base import AIProvider
from app.services.ai.groq_provider import GroqProvider


@lru_cache
def create_ai_provider(provider_type: str = "groq") -> AIProvider:
    """
    Factory function to construct AIProvider instance.

    Supported provider types: 'groq' (default), 'openai' (future), 'gemini' (future).
    """
    if provider_type.lower() == "groq":
        return GroqProvider()

    raise ValueError(f"Unsupported AI provider type: {provider_type}")


def get_ai_provider(
    settings: Settings = Depends(get_settings),
) -> AIProvider:
    """
    FastAPI dependency yielding the configured AIProvider implementation.

    Usage:
        ai_provider: AIProvider = Depends(get_ai_provider)
    """
    return create_ai_provider(provider_type="groq")
