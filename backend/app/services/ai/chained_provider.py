"""
Chained AI Provider Implementation.
Tries multiple configured providers in sequence (e.g. Gemini -> Groq -> OpenAI)
with automatic failover on authentication errors, rate limits, or provider downtime.
"""

from __future__ import annotations

from typing import Any, TypeVar

from pydantic import BaseModel

from app.core.logging import get_logger
from app.services.ai.base import AIProvider, AIRequest, AIResponse
from app.services.ai.exceptions import AIProviderError

logger = get_logger(__name__)

T = TypeVar("T", bound=BaseModel)


class ChainedAIProvider(AIProvider):
    """
    Orchestrates multiple AI Providers with seamless automatic failover.
    """

    def __init__(self, providers: list[AIProvider]) -> None:
        self.providers = [p for p in providers if p is not None]
        if not self.providers:
            raise ValueError("ChainedAIProvider requires at least one provider.")

    @property
    def provider_name(self) -> str:
        names = "+".join(p.provider_name for p in self.providers)
        return f"chained[{names}]"

    @property
    def primary_provider(self) -> AIProvider:
        return self.providers[0]

    async def generate(self, request: AIRequest) -> AIResponse:
        """Attempt completion through provider chain until one succeeds."""
        last_error: Exception | None = None

        for idx, provider in enumerate(self.providers):
            try:
                logger.info(
                    "Attempting AI generation via provider",
                    provider=provider.provider_name,
                    chain_index=idx,
                    total_providers=len(self.providers),
                )
                response = await provider.generate(request)
                return response
            except Exception as exc:
                logger.warning(
                    "Provider in chain failed; falling back to next provider",
                    failed_provider=provider.provider_name,
                    error=str(exc),
                    next_provider_available=(idx + 1 < len(self.providers)),
                )
                last_error = exc

        logger.error("All AI providers in chain failed", error=str(last_error))
        if last_error:
            raise last_error
        raise AIProviderError(message="All providers in chain failed without response", provider=self.provider_name)

    async def generate_json(
        self,
        request: AIRequest,
        model_cls: type[T] | None = None,
    ) -> Any:
        """Attempt structured JSON completion through provider chain."""
        last_error: Exception | None = None

        for idx, provider in enumerate(self.providers):
            try:
                logger.info(
                    "Attempting AI JSON generation via provider",
                    provider=provider.provider_name,
                    chain_index=idx,
                )
                return await provider.generate_json(request, model_cls=model_cls)
            except Exception as exc:
                logger.warning(
                    "Provider in chain failed for JSON generation; trying next",
                    failed_provider=provider.provider_name,
                    error=str(exc),
                )
                last_error = exc

        logger.error("All AI providers in chain failed for JSON generation", error=str(last_error))
        if last_error:
            raise last_error
        raise AIProviderError(message="All providers in chain failed for JSON generation", provider=self.provider_name)

    async def health_check(self) -> bool:
        """Return True if at least one provider in chain is healthy."""
        for provider in self.providers:
            try:
                if await provider.health_check():
                    return True
            except Exception:
                continue
        return False
