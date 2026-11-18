"""
Unit tests for the v3 AI layer: DTOs, OpenAI-compatible provider (mock HTTP),
tool calling, JSON parsing, model fallback, chain failover and AIUnavailableError.
No network access.
"""

from __future__ import annotations

import json

import httpx
import pytest

from app.services.ai import (
    AIRequest,
    AISchemaParseError,
    AIUnavailableError,
    ChainedAIProvider,
    ChatMessage,
    OpenAICompatibleProvider,
    ToolSpec,
)
from app.services.ai.base import AIResponse, clean_model_text
from app.services.ai.exceptions import AIAuthenticationError


def _completion(content: str = "ok", tool_calls: list | None = None, model: str = "m1") -> dict:
    msg: dict = {"role": "assistant", "content": content}
    if tool_calls:
        msg["tool_calls"] = tool_calls
        msg["content"] = None
    return {
        "model": model,
        "choices": [{"message": msg, "finish_reason": "tool_calls" if tool_calls else "stop"}],
        "usage": {"prompt_tokens": 10, "completion_tokens": 5, "total_tokens": 15},
    }


def _provider(handler, name: str = "groq", models: list[str] | None = None, key: str = "gsk_" + "k" * 30) -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider(
        name, "https://llm.test/v1", key, models or ["m1", "m2"], transport=httpx.MockTransport(handler)
    )


# ── DTOs ───────────────────────────────────────────────────────────────── #
def test_request_requires_prompt_or_messages() -> None:
    with pytest.raises(ValueError):
        AIRequest()
    assert AIRequest(prompt="hi").to_openai_messages() == [{"role": "user", "content": "hi"}]


def test_request_messages_prepend_system_prompt() -> None:
    req = AIRequest(system_prompt="sys", messages=[ChatMessage(role="user", content="q")])
    msgs = req.to_openai_messages()
    assert msgs[0] == {"role": "system", "content": "sys"} and msgs[1]["content"] == "q"


def test_parse_json_tolerates_fences_and_prose() -> None:
    r = AIResponse(content='Here you go:\n```json\n{"a": 1}\n```', model="m", provider="p")
    assert r.parse_as_json() == {"a": 1}
    with pytest.raises(AISchemaParseError):
        AIResponse(content="not json", model="m", provider="p").parse_as_json()


def test_clean_model_text_strips_reasoning() -> None:
    assert clean_model_text("<think>plan</think>\nAnswer") == "Answer"


# ── Provider ───────────────────────────────────────────────────────────── #
@pytest.mark.asyncio
async def test_generate_text_and_payload() -> None:
    seen: dict = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen.update(json.loads(request.content))
        assert request.headers["Authorization"].startswith("Bearer gsk_")
        return httpx.Response(200, json=_completion("Section 438 provides anticipatory bail."))

    res = await _provider(handler).generate(AIRequest(prompt="q", response_format="json_object", temperature=0.0))
    assert res.content.startswith("Section 438") and res.provider == "groq" and res.usage.total_tokens == 15
    assert seen["model"] == "m1" and seen["response_format"] == {"type": "json_object"} and seen["temperature"] == 0.0


@pytest.mark.asyncio
async def test_tool_calls_are_returned() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        assert body["tools"][0]["function"]["name"] == "get_statute" and body["tool_choice"] == "auto"
        return httpx.Response(200, json=_completion(tool_calls=[
            {"id": "c1", "type": "function", "function": {"name": "get_statute", "arguments": '{"act": "constitution", "number": "21"}'}}
        ]))

    tool = ToolSpec(name="get_statute", description="d", parameters={"type": "object", "properties": {}})
    res = await _provider(handler).generate(AIRequest(prompt="Article 21?", tools=[tool]))
    assert res.tool_calls[0].name == "get_statute"
    assert res.tool_calls[0].parsed_arguments() == {"act": "constitution", "number": "21"}


@pytest.mark.asyncio
async def test_model_fallback_on_rate_limit() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        model = json.loads(request.content)["model"]
        calls.append(model)
        return httpx.Response(429, json={"error": {"message": "slow down"}}) if model == "m1" else httpx.Response(200, json=_completion(model=model))

    res = await _provider(handler).generate(AIRequest(prompt="q"))
    assert calls == ["m1", "m2"] and res.model == "m2"


@pytest.mark.asyncio
async def test_backs_off_and_retries_when_all_models_rate_limited() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(json.loads(request.content)["model"])
        if len(calls) <= 2:  # both models limited on the first pass
            return httpx.Response(429, headers={"retry-after": "0"}, json={"error": {"message": "limit"}})
        return httpx.Response(200, json=_completion(model=calls[-1]))

    res = await _provider(handler).generate(AIRequest(prompt="q"))
    assert calls == ["m1", "m2", "m1"] and res.model == "m1"


@pytest.mark.asyncio
async def test_auth_failure_stops_immediately() -> None:
    calls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(json.loads(request.content)["model"])
        return httpx.Response(401, json={"error": {"message": "bad key"}})

    with pytest.raises(AIAuthenticationError):
        await _provider(handler).generate(AIRequest(prompt="q"))
    assert calls == ["m1"]


def test_is_configured_rules() -> None:
    assert not _provider(lambda r: None, key="").is_configured()
    assert not _provider(lambda r: None, key="gsk_placeholder_value").is_configured()
    keyless = OpenAICompatibleProvider("ollama", "http://localhost:11434/v1", None, ["qwen"], requires_key=False)
    assert keyless.is_configured()


# ── Chain ──────────────────────────────────────────────────────────────── #
@pytest.mark.asyncio
async def test_chain_fails_over_to_next_provider() -> None:
    bad = _provider(lambda r: httpx.Response(401, json={}), name="groq")
    good = _provider(lambda r: httpx.Response(200, json=_completion("from ollama")), name="ollama")
    res = await ChainedAIProvider([bad, good]).generate(AIRequest(prompt="q"))
    assert res.provider == "ollama" and res.content == "from ollama"


@pytest.mark.asyncio
async def test_chain_json_skips_provider_with_invalid_json() -> None:
    p1 = _provider(lambda r: httpx.Response(200, json=_completion("not json")), name="groq")
    p2 = _provider(lambda r: httpx.Response(200, json=_completion('{"ok": true}')), name="openrouter")
    assert await ChainedAIProvider([p1, p2]).generate_json(AIRequest(prompt="q")) == {"ok": True}


@pytest.mark.asyncio
async def test_chain_all_fail_raises_unavailable() -> None:
    bad = _provider(lambda r: httpx.Response(500, json={}), name="groq")
    unconfigured = _provider(lambda r: None, name="cerebras", key="")
    with pytest.raises(AIUnavailableError) as exc:
        await ChainedAIProvider([bad, unconfigured]).generate(AIRequest(prompt="q"))
    assert exc.value.attempts == [{"provider": "groq", "error": "AIProviderError"}]


@pytest.mark.asyncio
async def test_empty_chain_raises_unavailable() -> None:
    with pytest.raises(AIUnavailableError):
        await ChainedAIProvider([]).generate(AIRequest(prompt="q"))
