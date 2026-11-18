"""
Google Gemini AI Provider Implementation.
Uses Google Gemini OpenAI-compatible Chat Completions API with model fallback, retries, and rate-limit handling.
"""

from __future__ import annotations

import json
import time
from typing import Any, TypeVar

import httpx
from pydantic import BaseModel

from app.core.config import settings
from app.core.logging import get_logger
from app.services.ai.base import AIProvider, AIRequest, AIResponse, TokenUsage
from app.services.ai.exceptions import (
    AIAuthenticationError,
    AIProviderError,
    AIRateLimitError,
    AISchemaParseError,
    AITimeoutError,
)

logger = get_logger(__name__)

T = TypeVar("T", bound=BaseModel)


class GeminiProvider(AIProvider):
    """Production Google Gemini LLM provider implementation."""

    def __init__(
        self,
        api_key: str | None = None,
        primary_model: str | None = None,
        fallback_model: str | None = None,
        base_url: str | None = None,
        timeout: float | None = None,
    ) -> None:
        self.api_key = api_key or settings.gemini_api_key
        self.primary_model = primary_model or settings.gemini_primary_model
        self.fallback_model = fallback_model or settings.gemini_fallback_model
        self.base_url = (base_url or settings.gemini_base_url).rstrip("/")
        self.timeout = timeout or float(settings.gemini_timeout_seconds)

    @property
    def provider_name(self) -> str:
        return "gemini"

    def is_configured(self) -> bool:
        """Check if provider has a non-placeholder API key."""
        return bool(self.api_key and not self.api_key.startswith("gsk_placeholder") and len(self.api_key) > 10)

    async def generate(self, request: AIRequest) -> AIResponse:
        """Execute text completion with model fallback and retries."""
        if not self.is_configured():
            raise AIAuthenticationError(
                message="Gemini API key is not configured.",
                provider=self.provider_name,
            )

        target_model = request.model or self.primary_model
        temperature = request.temperature if request.temperature is not None else 0.2
        max_tokens = request.max_tokens or 4096

        messages: list[dict[str, str]] = []
        if request.system_prompt:
            messages.append({"role": "system", "content": request.system_prompt})
        messages.append({"role": "user", "content": request.prompt})

        payload: dict[str, Any] = {
            "model": target_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if request.response_format == "json_object":
            payload["response_format"] = {"type": "json_object"}

        start_time = time.perf_counter()

        models_to_try = [target_model]
        if self.fallback_model and self.fallback_model != target_model:
            models_to_try.append(self.fallback_model)

        last_exception: Exception | None = None

        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "x-goog-api-key": self.api_key,
            "Content-Type": "application/json",
        }

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            for model in models_to_try:
                payload["model"] = model
                try:
                    logger.info(
                        "Executing Gemini LLM request",
                        provider=self.provider_name,
                        model=model,
                        response_format=request.response_format,
                    )

                    resp = await client.post(
                        f"{self.base_url}/chat/completions",
                        headers=headers,
                        json=payload,
                    )

                    if resp.status_code in (401, 403):
                        raise AIAuthenticationError(
                            message=f"Gemini authentication failed (HTTP {resp.status_code}): {resp.text}",
                            provider=self.provider_name,
                            model=model,
                        )

                    if resp.status_code == 429:
                        logger.warning("Gemini rate limit encountered", model=model)
                        last_exception = AIRateLimitError(
                            message=f"Gemini rate limit exceeded: {resp.text}",
                            provider=self.provider_name,
                            model=model,
                        )
                        continue

                    if resp.status_code >= 500:
                        logger.warning("Gemini 5xx service unavailable", model=model, status=resp.status_code)
                        last_exception = AIProviderError(
                            message=f"Gemini server error (HTTP {resp.status_code})",
                            provider=self.provider_name,
                            model=model,
                        )
                        continue

                    if resp.status_code != 200:
                        raise AIProviderError(
                            message=f"Gemini API returned error HTTP {resp.status_code}: {resp.text}",
                            provider=self.provider_name,
                            model=model,
                        )

                    data = resp.json()
                    elapsed_ms = (time.perf_counter() - start_time) * 1000.0
                    choices = data.get("choices", [])
                    if not choices:
                        raise AIProviderError(
                            message="Gemini returned empty choices array",
                            provider=self.provider_name,
                            model=model,
                        )

                    choice = choices[0]
                    content = choice.get("message", {}).get("content", "")
                    finish_reason = choice.get("finish_reason", "stop")

                    usage_raw = data.get("usage", {})
                    token_usage = TokenUsage(
                        prompt_tokens=usage_raw.get("prompt_tokens", 0),
                        completion_tokens=usage_raw.get("completion_tokens", 0),
                        total_tokens=usage_raw.get("total_tokens", 0),
                    )

                    return AIResponse(
                        content=content,
                        model=model,
                        provider=self.provider_name,
                        usage=token_usage,
                        finish_reason=finish_reason,
                        latency_ms=elapsed_ms,
                    )

                except (httpx.TimeoutException, TimeoutError) as exc:
                    logger.warning("Gemini request timed out", model=model, error=str(exc))
                    last_exception = AITimeoutError(
                        message=f"Gemini request timed out: {exc!s}",
                        provider=self.provider_name,
                        model=model,
                        raw_error=exc,
                    )
                    continue

                except (AIAuthenticationError, AIRateLimitError, AIProviderError):
                    raise

                except Exception as exc:
                    logger.exception("Unexpected error during Gemini inference", model=model, error=str(exc))
                    last_exception = AIProviderError(
                        message=f"Gemini unexpected inference error: {exc!s}",
                        provider=self.provider_name,
                        model=model,
                        raw_error=exc,
                    )
                    continue

        if last_exception:
            raise last_exception
        raise AIProviderError(message="All Gemini models exhausted without response", provider=self.provider_name)

    async def generate_json(
        self,
        request: AIRequest,
        model_cls: type[T] | None = None,
    ) -> Any:
        """Enforce JSON mode and parse/validate response."""
        json_request = request.model_copy(update={"response_format": "json_object"})

        if not json_request.system_prompt:
            json_request.system_prompt = "You are a legal AI assistant. Output exclusively valid JSON."
        else:
            json_request.system_prompt += "\nOutput exclusively valid, syntactically correct JSON."

        ai_response = await self.generate(json_request)

        if model_cls is not None:
            return ai_response.parse_as_model(model_cls)

        try:
            return json.loads(ai_response.content)
        except json.JSONDecodeError as exc:
            # Fallback regex extraction if model wrapped in markdown fences
            import re
            fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", ai_response.content)
            if fence_match:
                try:
                    return json.loads(fence_match.group(1))
                except Exception:
                    pass
            raise AISchemaParseError(
                message=f"Failed to parse Gemini response as JSON: {exc!s}",
                provider=self.provider_name,
                model=ai_response.model,
                raw_error=exc,
            ) from exc

    async def health_check(self) -> bool:
        """Health check via simple lightweight ping."""
        if not self.is_configured():
            return False
        try:
            req = AIRequest(
                prompt="ping",
                max_tokens=5,
                temperature=0.0,
            )
            resp = await self.generate(req)
            return bool(resp.content)
        except Exception as exc:
            logger.warning("Gemini health check probe failed", error=str(exc))
            return False
