"""
One provider class for every OpenAI-compatible Chat Completions endpoint:
Groq, OpenRouter, Cerebras, Ollama (local) and OpenAI.

Per-provider behaviour is configuration only (base URL, key, ordered model list).
Within a provider, models are tried in order on rate limits / 5xx / unknown-model
errors; authentication failures stop immediately (other models won't help).
"""

from __future__ import annotations

import asyncio
import re
import time
from typing import Any

import httpx

from app.core.logging import get_logger
from app.services.ai.base import AIProvider, AIRequest, AIResponse, TokenUsage, ToolCall, clean_model_text
from app.services.ai.exceptions import (
    AIAuthenticationError,
    AIProviderError,
    AIRateLimitError,
    AITimeoutError,
)

logger = get_logger(__name__)


class OpenAICompatibleProvider(AIProvider):
    """Chat Completions client with model fallback, tool calling and telemetry."""

    def __init__(
        self,
        name: str,
        base_url: str,
        api_key: str | None,
        models: list[str],
        timeout_seconds: float = 60.0,
        requires_key: bool = True,
        default_temperature: float = 0.1,
        default_max_tokens: int = 4096,
        extra_headers: dict[str, str] | None = None,
        extra_payload: dict[str, Any] | None = None,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._transport = transport  # injectable for tests
        self.rate_limit_retries = 2      # extra passes over the models after a provider-requested wait (free-tier TPM windows refill within seconds)
        self.max_rate_limit_wait = 12.0  # seconds; keeps API latency bounded
        self.extra_payload = extra_payload or {}
        self._name = name
        self.base_url = (base_url or "").rstrip("/")
        self.api_key = (api_key or "").strip()
        self.models = [m.strip() for m in models if m and m.strip()]
        self.timeout_seconds = timeout_seconds
        self.requires_key = requires_key
        self.default_temperature = default_temperature
        self.default_max_tokens = default_max_tokens
        self.extra_headers = extra_headers or {}

    @property
    def provider_name(self) -> str:
        return self._name

    def is_configured(self) -> bool:
        if not self.base_url or not self.models:
            return False
        if not self.requires_key:
            return True
        return len(self.api_key) > 10 and "placeholder" not in self.api_key.lower()

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json", **self.extra_headers}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _payload(self, request: AIRequest, model: str) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": model,
            "messages": request.to_openai_messages(),
            "temperature": request.temperature if request.temperature is not None else self.default_temperature,
            "max_tokens": request.max_tokens or self.default_max_tokens,
            **self.extra_payload,
        }
        if request.response_format == "json_object":
            payload["response_format"] = {"type": "json_object"}
        if request.tools:
            payload["tools"] = [t.to_openai() for t in request.tools]
            payload["tool_choice"] = request.tool_choice or "auto"
        return payload

    async def generate(self, request: AIRequest) -> AIResponse:
        if not self.is_configured():
            raise AIAuthenticationError(message="Provider is not configured", provider=self.provider_name)

        models = [request.model] if request.model else self.models
        last_error: Exception | None = None

        async with httpx.AsyncClient(timeout=self.timeout_seconds, transport=self._transport) as client:
            for attempt in range(1 + self.rate_limit_retries):
                retry_waits: list[float] = []
                for model in models:
                    started = time.perf_counter()
                    try:
                        resp = await client.post(
                            f"{self.base_url}/chat/completions",
                            headers=self._headers(),
                            json=self._payload(request, model),
                        )
                    except httpx.TimeoutException as exc:
                        last_error = AITimeoutError(message="Request timed out", provider=self.provider_name, model=model, raw_error=exc)
                        self._record(model, started, success=False, request=request)
                        continue
                    except httpx.HTTPError as exc:
                        last_error = AIProviderError(message=f"Connection error: {type(exc).__name__}", provider=self.provider_name, model=model, raw_error=exc)
                        self._record(model, started, success=False, request=request)
                        continue

                    if resp.status_code in (401, 403):
                        self._record(model, started, success=False, request=request)
                        raise AIAuthenticationError(message=f"Authentication failed (HTTP {resp.status_code})", provider=self.provider_name, model=model)
                    if resp.status_code == 429:
                        last_error = AIRateLimitError(message="Rate limit exceeded", provider=self.provider_name, model=model)
                        retry_waits.append(_retry_after_seconds(resp))
                        self._record(model, started, success=False, request=request)
                        continue
                    if resp.status_code >= 400:
                        detail = _error_detail(resp)
                        last_error = AIProviderError(message=f"HTTP {resp.status_code}: {detail}", provider=self.provider_name, model=model)
                        self._record(model, started, success=False, request=request)
                        # 4xx other than auth/rate-limit (e.g. unknown model, bad tool schema): try next model.
                        continue

                    return self._parse(resp.json(), model, started, request)

                # Every model was rate-limited: wait what the provider asks (bounded), then retry once.
                if len(retry_waits) == len(models) and attempt < self.rate_limit_retries:
                    wait = min(max(min(retry_waits), 0.2), self.max_rate_limit_wait)
                    logger.info("All models rate-limited; backing off", provider=self.provider_name, wait_s=round(wait, 1))
                    await asyncio.sleep(wait)
                    continue
                break

        assert last_error is not None
        raise last_error

    def _parse(self, data: dict[str, Any], model: str, started: float, request: AIRequest) -> AIResponse:
        elapsed_ms = (time.perf_counter() - started) * 1000
        choices = data.get("choices") or []
        if not choices:
            self._record(model, started, success=False, request=request)
            raise AIProviderError(message="Empty choices in response", provider=self.provider_name, model=model)

        message = choices[0].get("message") or {}
        tool_calls = [
            ToolCall(
                id=tc.get("id") or f"call_{i}",
                name=(tc.get("function") or {}).get("name", ""),
                arguments=(tc.get("function") or {}).get("arguments") or "{}",
            )
            for i, tc in enumerate(message.get("tool_calls") or [])
        ]
        usage_raw = data.get("usage") or {}
        usage = TokenUsage(
            prompt_tokens=int(usage_raw.get("prompt_tokens") or 0),
            completion_tokens=int(usage_raw.get("completion_tokens") or 0),
            total_tokens=int(usage_raw.get("total_tokens") or 0),
        )
        self._record(model, started, success=True, request=request, usage=usage)
        logger.info("LLM response", provider=self.provider_name, model=model, latency_ms=round(elapsed_ms, 1), tokens=usage.total_tokens, tool_calls=len(tool_calls))
        return AIResponse(
            content=clean_model_text(message.get("content") or ""),
            model=data.get("model") or model,
            provider=self.provider_name,
            usage=usage,
            finish_reason=choices[0].get("finish_reason") or "stop",
            latency_ms=elapsed_ms,
            tool_calls=tool_calls,
        )

    def _record(self, model: str, started: float, success: bool, request: AIRequest, usage: TokenUsage | None = None) -> None:
        try:
            from app.services.analytics.api_tracker import api_tracker

            api_tracker.record_llm_call(
                provider=self.provider_name,
                model=model,
                latency_ms=(time.perf_counter() - started) * 1000,
                prompt_tokens=usage.prompt_tokens if usage else 0,
                completion_tokens=usage.completion_tokens if usage else 0,
                success=success,
                purpose=str(request.metadata.get("purpose", "Legal reasoning")),
            )
        except Exception:  # telemetry must never break inference
            pass

    async def health_check(self) -> bool:
        if not self.is_configured():
            return False
        try:
            async with httpx.AsyncClient(timeout=10.0, transport=self._transport) as client:
                resp = await client.get(f"{self.base_url}/models", headers=self._headers())
                return resp.status_code == 200
        except httpx.HTTPError:
            return False


def _retry_after_seconds(resp: httpx.Response) -> float:
    """Seconds to wait from Retry-After (or Groq's 'try again in Xs' message); default 2s."""
    header = resp.headers.get("retry-after")
    if header:
        try:
            return float(header)
        except ValueError:
            pass
    m = re.search(r"try again in ([\d.]+)\s*(ms|s)", _error_detail(resp))
    if m:
        value = float(m.group(1))
        return value / 1000 if m.group(2) == "ms" else value
    return 2.0


def _error_detail(resp: httpx.Response) -> str:
    try:
        body = resp.json()
        err = body.get("error") if isinstance(body, dict) else None
        if isinstance(err, dict):
            return str(err.get("message", ""))[:200]
        return str(err or body)[:200]
    except ValueError:
        return resp.text[:200]
