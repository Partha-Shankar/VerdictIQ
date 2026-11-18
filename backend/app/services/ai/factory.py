"""
AI Provider Factory and FastAPI Dependency Injection Provider.
Supports Gemini, Groq, OpenAI, and Chained Multi-Provider Automatic Failover.
"""

from __future__ import annotations

from functools import lru_cache

from fastapi import Depends

from app.core.config import Settings, get_settings, settings
from app.services.ai.base import AIProvider
from app.services.ai.chained_provider import ChainedAIProvider
from app.services.ai.gemini_provider import GeminiProvider
from app.services.ai.groq_provider import GroqProvider
from app.services.ai.openai_provider import OpenAIProvider


@lru_cache
def create_ai_provider(provider_type: str | None = None) -> AIProvider:
    """
    Factory function to construct AIProvider instance.

    Supported provider types:
    - 'auto': Builds a multi-provider failover chain based on configured API keys.
    - 'gemini': Google Gemini (gemini-3.1-flash-lite / gemini-3.8-flash)
    - 'groq': Groq Cloud (llama-3.3-70b-versatile / llama-3.1-8b-instant)
    - 'openai': OpenAI (gpt-4o / gpt-4o-mini)
    """
    selected_type = (provider_type or settings.ai_provider or "auto").lower()

    if selected_type == "gemini":
        return GeminiProvider()
    if selected_type == "groq":
        return GroqProvider()
    if selected_type == "openai":
        return OpenAIProvider()

    # 'auto' or default: assemble available active providers in order of priority
    providers: list[AIProvider] = []

    # Priority 1: Gemini (if active key configured)
    if settings.gemini_api_key and len(settings.gemini_api_key) > 10:
        providers.append(GeminiProvider())

    # Priority 2: Groq (if key configured and not dummy placeholder)
    if settings.groq_api_key and not settings.groq_api_key.startswith("gsk_placeholder"):
        providers.append(GroqProvider())

    # Priority 3: OpenAI (if key configured)
    if settings.openai_api_key and len(settings.openai_api_key) > 10:
        providers.append(OpenAIProvider())

    # Fallback default if nothing else detected
    if not providers:
        providers.append(GroqProvider())

    if len(providers) == 1:
        return providers[0]

    return ChainedAIProvider(providers)


def get_ai_provider(
    custom_settings: Any = Depends(get_settings),
) -> AIProvider:
    """
    FastAPI dependency yielding the configured AIProvider implementation.

    Usage:
        ai_provider: AIProvider = Depends(get_ai_provider)
    """
    provider_type = "groq"
    if isinstance(custom_settings, Settings):
        provider_type = custom_settings.ai_provider
    elif hasattr(settings, "ai_provider") and settings.ai_provider != "auto":
        provider_type = settings.ai_provider
    return create_ai_provider(provider_type=provider_type)
