"""
LLM provider factory.

`create_ai_provider()` returns a ChainedAIProvider over every configured provider in
`settings.llm_providers` order (default: groq → openrouter → cerebras → ollama → openai).
Unconfigured providers are skipped; Ollama is used only outside production.
If nothing is configured, calls raise AIUnavailableError (HTTP 503) — never fake output.
"""

from __future__ import annotations

from functools import lru_cache

from app.core.config import settings
from app.services.ai.base import AIProvider
from app.services.ai.chained_provider import ChainedAIProvider
from app.services.ai.openai_compatible import OpenAICompatibleProvider


def _split(value: str) -> list[str]:
    return [v.strip() for v in (value or "").split(",") if v.strip()]


def build_provider(name: str) -> OpenAICompatibleProvider | None:
    """Construct one named provider from settings (None if the name is unknown)."""
    common = {
        "timeout_seconds": float(settings.llm_timeout_seconds),
        "default_temperature": settings.llm_temperature,
        "default_max_tokens": settings.llm_max_tokens,
    }
    name = name.strip().lower()
    if name == "groq":
        return OpenAICompatibleProvider("groq", settings.groq_base_url, settings.groq_api_key, _split(settings.groq_models), **common)
    if name == "openrouter":
        return OpenAICompatibleProvider(
            "openrouter",
            settings.openrouter_base_url,
            settings.openrouter_api_key,
            _split(settings.openrouter_models),
            extra_headers={"X-Title": "VerdictIQ"},
            **common,
        )
    if name == "cerebras":
        return OpenAICompatibleProvider("cerebras", settings.cerebras_base_url, settings.cerebras_api_key, _split(settings.cerebras_models), **common)
    if name == "ollama":
        if settings.is_production or not settings.ollama_base_url:
            return None
        return OpenAICompatibleProvider(
            "ollama",
            settings.ollama_base_url,
            None,
            _split(settings.ollama_models),
            requires_key=False,
            extra_payload={"reasoning_effort": "none"},  # qwen3.x would otherwise spend the budget "thinking"
            **{**common, "timeout_seconds": max(common["timeout_seconds"], 180.0)},  # CPU inference is slow
        )
    if name == "openai":
        return OpenAICompatibleProvider("openai", settings.openai_base_url, settings.openai_api_key, _split(settings.openai_models), **common)
    return None


def _cloudflare_provider() -> AIProvider | None:
    from app.services.ai.cloudflare_provider import CloudflareWorkerProvider

    provider = CloudflareWorkerProvider()
    return provider if provider.is_configured() else None


@lru_cache
def create_ai_provider(provider_type: str | None = None) -> AIProvider:
    """
    Build the LLM provider.

    provider_type: None / "auto" → failover chain over all configured providers;
    a provider name ("groq", "ollama", …) → a chain containing only that provider.
    """
    selected = (provider_type or "auto").strip().lower()
    names = _split(settings.llm_providers) if selected == "auto" else [selected]
    providers: list[AIProvider] = [p for p in (build_provider(n) for n in names if n != "cloudflare") if p is not None]
    # Cloudflare Workers AI (workers/verdictiq-ai) is always the last resort when it is configured.
    if selected in ("auto", "cloudflare") and (cf := _cloudflare_provider()) is not None:
        providers.append(cf)
    return ChainedAIProvider(providers)


def reset_ai_provider_cache() -> None:
    """Clear the cached provider (tests / settings reload)."""
    create_ai_provider.cache_clear()


def get_ai_provider() -> AIProvider:
    """FastAPI dependency: the default failover chain."""
    return create_ai_provider()
