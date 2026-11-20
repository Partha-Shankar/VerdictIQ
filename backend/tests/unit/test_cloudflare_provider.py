"""Cloudflare Workers AI joins the language-model chain last, and never fakes tool calls."""

from __future__ import annotations

from typing import Any

import pytest

from app.services.ai import cloudflare_worker, factory
from app.services.ai.base import AIRequest, ToolSpec
from app.services.ai.cloudflare_provider import CloudflareWorkerProvider
from app.services.ai.exceptions import AIProviderError


def test_cloudflare_is_last_in_the_chain(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cloudflare_worker, "is_configured", lambda: True)
    factory.reset_ai_provider_cache()
    try:
        chain = factory.create_ai_provider()
        assert chain.providers and chain.providers[-1].provider_name == "cloudflare"
    finally:
        factory.reset_ai_provider_cache()


def test_cloudflare_absent_when_not_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(cloudflare_worker, "is_configured", lambda: False)
    factory.reset_ai_provider_cache()
    try:
        assert all(p.provider_name != "cloudflare" for p in factory.create_ai_provider().providers)
    finally:
        factory.reset_ai_provider_cache()


@pytest.mark.asyncio
async def test_declines_tool_calls_and_answers_plain_requests(monkeypatch: pytest.MonkeyPatch) -> None:
    seen: dict[str, Any] = {}

    async def fake_chat(messages: list[dict[str, str]], max_tokens: int = 900, temperature: float = 0.2, timeout: float = 40.0) -> str:
        seen["messages"] = messages
        return '{"ok": true}'

    monkeypatch.setattr(cloudflare_worker, "chat", fake_chat)
    p = CloudflareWorkerProvider()
    with pytest.raises(AIProviderError):
        await p.generate(AIRequest(prompt="x", tools=[ToolSpec(name="search", description="d")]))
    data = await p.generate_json(AIRequest(prompt="Give JSON", system_prompt="Be brief"))
    assert data == {"ok": True}
    assert seen["messages"][0]["content"].startswith("Respond with one valid JSON object")


def test_worker_key_is_derived_not_stored(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.core.config import settings

    monkeypatch.setattr(settings, "cf_ai_worker_key", "")
    monkeypatch.setattr(settings, "qdrant_api_key", "abc")
    k = cloudflare_worker.worker_key()
    assert len(k) == 40 and k != "abc"
    monkeypatch.setattr(settings, "cf_ai_worker_key", "explicit")
    assert cloudflare_worker.worker_key() == "explicit"
