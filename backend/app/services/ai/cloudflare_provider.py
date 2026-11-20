"""
Cloudflare Workers AI as the last language model in the failover chain (via workers/verdictiq-ai).

Used only when every other configured provider has failed. It serves plain completions and JSON mode;
requests that need tool calls (the JurisConsult agent loop) are declined so the chain reports honestly.
"""

from __future__ import annotations

import time

from app.services.ai import cloudflare_worker
from app.services.ai.base import AIProvider, AIRequest, AIResponse
from app.services.ai.exceptions import AIProviderError

MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"
_JSON_RULE = "Respond with one valid JSON object only — no prose, no code fences."


class CloudflareWorkerProvider(AIProvider):
    @property
    def provider_name(self) -> str:
        return "cloudflare"

    def is_configured(self) -> bool:
        return cloudflare_worker.is_configured()

    async def generate(self, request: AIRequest) -> AIResponse:
        if request.tools:
            raise AIProviderError("The Cloudflare fallback does not run tool calls", provider="cloudflare", model=MODEL)
        messages = [
            {"role": m["role"], "content": m.get("content") if isinstance(m.get("content"), str) else str(m.get("content") or "")}
            for m in request.to_openai_messages()
            if m.get("role") in ("system", "user", "assistant")
        ]
        if request.response_format == "json_object":
            messages.insert(0, {"role": "system", "content": _JSON_RULE})
        t0 = time.perf_counter()
        text = await cloudflare_worker.chat(
            messages,
            max_tokens=min(int(request.max_tokens or 900), 1500),
            temperature=0.2 if request.temperature is None else float(request.temperature),
        )
        if text is None:
            raise AIProviderError("Cloudflare Workers AI is unavailable", provider="cloudflare", model=MODEL)
        return AIResponse(content=text, model=MODEL, provider="cloudflare", latency_ms=(time.perf_counter() - t0) * 1000.0)

    async def health_check(self) -> bool:
        return self.is_configured()
