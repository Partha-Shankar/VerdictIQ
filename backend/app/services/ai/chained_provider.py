"""
Chained provider: tries each configured provider in order and fails over on any
error. If every provider fails, raises AIUnavailableError (→ HTTP 503 upstream).
"""

from __future__ import annotations

from typing import Any, TypeVar

from pydantic import BaseModel

from app.core.logging import get_logger
from app.services.ai.base import AIProvider, AIRequest, AIResponse
from app.services.ai.exceptions import AISchemaParseError, AIUnavailableError

logger = get_logger(__name__)

T = TypeVar("T", bound=BaseModel)


class ChainedAIProvider(AIProvider):
    """Ordered failover across providers (e.g. groq → openrouter → cerebras → ollama)."""

    def __init__(self, providers: list[AIProvider]) -> None:
        self.providers = [p for p in providers if p is not None]

    @property
    def provider_name(self) -> str:
        return "chain[" + "+".join(p.provider_name for p in self.providers) + "]"

    def is_configured(self) -> bool:
        return any(p.is_configured() for p in self.providers)

    async def generate(self, request: AIRequest) -> AIResponse:
        attempts: list[dict[str, str]] = []
        for provider in self.providers:
            if not provider.is_configured():
                continue
            try:
                return await provider.generate(request)
            except Exception as exc:  # noqa: BLE001 — any failure → next provider
                attempts.append({"provider": provider.provider_name, "error": type(exc).__name__})
                logger.warning("LLM provider failed; trying next", provider=provider.provider_name, error=str(exc)[:300])
        logger.error("All LLM providers failed", attempts=attempts)
        raise AIUnavailableError(attempts=attempts)

    async def generate_json(self, request: AIRequest, model_cls: type[T] | None = None) -> Any:  # noqa: ANN401
        """JSON mode with failover: a provider returning unparseable JSON also counts as a failure."""
        attempts: list[dict[str, str]] = []
        for provider in self.providers:
            if not provider.is_configured():
                continue
            try:
                return await provider.generate_json(request, model_cls=model_cls)
            except AISchemaParseError as exc:
                attempts.append({"provider": provider.provider_name, "error": "AISchemaParseError"})
                logger.warning("Provider returned invalid JSON; trying next", provider=provider.provider_name, error=str(exc)[:300])
            except Exception as exc:  # noqa: BLE001
                attempts.append({"provider": provider.provider_name, "error": type(exc).__name__})
                logger.warning("LLM provider failed (JSON); trying next", provider=provider.provider_name, error=str(exc)[:300])
        logger.error("All LLM providers failed (JSON)", attempts=attempts)
        raise AIUnavailableError(attempts=attempts)

    async def health_check(self) -> bool:
        for provider in self.providers:
            if provider.is_configured() and await provider.health_check():
                return True
        return False
