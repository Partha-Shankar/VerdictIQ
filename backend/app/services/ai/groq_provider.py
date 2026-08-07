"""
Groq Cloud AI Provider Implementation.
Uses groq.AsyncGroq client with model fallback, retries, and rate-limit handling.
"""

from __future__ import annotations

import time
from typing import Any, TypeVar

from groq import AsyncGroq, AuthenticationError, InternalServerError, RateLimitError
from pydantic import BaseModel

from app.core.config import settings
from app.core.logging import get_logger
from app.services.ai.base import AIProvider, AIRequest, AIResponse, TokenUsage
from app.services.ai.exceptions import (
    AIAuthenticationError,
    AIProviderError,
    AIRateLimitError,
    AITimeoutError,
)

logger = get_logger(__name__)

T = TypeVar("T", bound=BaseModel)


class GroqProvider(AIProvider):
    """Production Groq LLM provider implementation."""

    def __init__(
        self,
        api_key: str | None = None,
        primary_model: str | None = None,
        fallback_model: str | None = None,
        timeout: float | None = None,
    ) -> None:
        self.api_key = api_key or settings.groq_api_key
        self.primary_model = primary_model or settings.groq_primary_model
        self.fallback_model = fallback_model or settings.groq_fallback_model
        self.timeout = timeout or float(settings.groq_timeout_seconds)

        self._client: AsyncGroq | None = None

    @property
    def provider_name(self) -> str:
        return "groq"

    def _get_client(self) -> AsyncGroq:
        if self._client is None:
            self._client = AsyncGroq(api_key=self.api_key, timeout=self.timeout)
        return self._client

    async def generate(self, request: AIRequest) -> AIResponse:
        """Execute text completion with model fallback and retries."""
        client = self._get_client()
        target_model = request.model or self.primary_model
        temp_setting = settings.groq_temperature
        temperature = request.temperature if request.temperature is not None else temp_setting
        max_tokens = request.max_tokens or settings.groq_max_tokens

        messages: list[dict[str, str]] = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append({"role": "user", "content": request.prompt})

        response_format_dict: dict[str, str] | None = None
        if request.response_format == "json_object":
            response_format_dict = {"type": "json_object"}

        start_time = time.perf_counter()

        # Try primary model first, fallback on rate limit / 5xx error
        models_to_try = [target_model]
        if target_model == self.primary_model and self.fallback_model != target_model:
            models_to_try.append(self.fallback_model)

        last_exception: Exception | None = None

        for model in models_to_try:
            try:
                logger.info(
                    "Executing Groq LLM request",
                    provider=self.provider_name,
                    model=model,
                    response_format=request.response_format,
                )

                completion = await client.chat.completions.create(
                    model=model,
                    messages=messages,  # type: ignore[arg-type]
                    temperature=temperature,
                    max_tokens=max_tokens,
                    response_format=response_format_dict,  # type: ignore[arg-type]
                )

                elapsed_ms = (time.perf_counter() - start_time) * 1000.0

                choice = completion.choices[0]
                content = choice.message.content or ""
                finish_reason = choice.finish_reason or "stop"

                usage_data = completion.usage
                prompt_tokens = usage_data.prompt_tokens if usage_data else 0
                completion_tokens = usage_data.completion_tokens if usage_data else 0
                total_tokens = usage_data.total_tokens if usage_data else 0

                # Future cost estimation hook (Groq pricing model approximation)
                estimated_cost = (prompt_tokens * 0.00000059) + (completion_tokens * 0.00000079)

                usage = TokenUsage(
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens,
                    estimated_cost_usd=estimated_cost,
                )

                from app.services.analytics.api_tracker import api_tracker

                api_tracker.record_groq_call(
                    model=model,
                    latency_ms=elapsed_ms,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    success=True,
                )

                logger.info(
                    "Groq LLM response received",
                    model=model,
                    latency_ms=round(elapsed_ms, 2),
                    total_tokens=total_tokens,
                )

                return AIResponse(
                    content=content,
                    model=model,
                    provider=self.provider_name,
                    usage=usage,
                    finish_reason=finish_reason,
                    latency_ms=elapsed_ms,
                )

            except AuthenticationError as exc:
                logger.error("Groq authentication failed", error=str(exc))
                raise AIAuthenticationError(
                    message="Invalid Groq API Key or unauthorized access",
                    provider=self.provider_name,
                    model=model,
                    raw_error=exc,
                ) from exc

            except RateLimitError as exc:
                logger.warning("Groq rate limit hit", model=model, error=str(exc))
                last_exception = AIRateLimitError(
                    message=f"Rate limit exceeded on model {model}",
                    provider=self.provider_name,
                    model=model,
                    raw_error=exc,
                )
                continue  # Try fallback model if available

            except InternalServerError as exc:
                logger.warning("Groq server 5xx error", model=model, error=str(exc))
                last_exception = AIProviderError(
                    message=f"Groq server error on model {model}",
                    provider=self.provider_name,
                    model=model,
                    raw_error=exc,
                )
                continue  # Try fallback model if available

            except Exception as exc:
                logger.error("Unexpected Groq LLM failure", model=model, error=str(exc))
                if "timeout" in str(exc).lower():
                    raise AITimeoutError(
                        message=f"Groq request timed out on model {model}",
                        provider=self.provider_name,
                        model=model,
                        raw_error=exc,
                    ) from exc
                raise AIProviderError(
                    message=f"Groq provider request failed: {exc!s}",
                    provider=self.provider_name,
                    model=model,
                    raw_error=exc,
                ) from exc

        # If all models failed, raise the last exception
        if last_exception:
            raise last_exception
        msg = "All Groq models failed to process request"
        raise AIProviderError(msg, provider=self.provider_name)

    async def generate_json(
        self,
        request: AIRequest,
        model_cls: type[T] | None = None,
    ) -> Any:  # noqa: ANN401
        """Execute request with JSON output format and optional Pydantic model validation."""
        request.response_format = "json_object"
        response = await self.generate(request)

        if model_cls is not None:
            return response.parse_as_model(model_cls)
        return response.parse_as_json()

    async def health_check(self) -> bool:
        """Check Groq API connectivity using a minimal token test prompt."""
        try:
            req = AIRequest(prompt="Ping", max_tokens=2, temperature=0.0)
            res = await self.generate(req)
            return bool(res.content)
        except Exception as exc:
            logger.warning("Groq health check failed", error=str(exc))
            return False
