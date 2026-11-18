"""
Unit tests for AI Provider Layer (AIRequest, AIResponse, GroqProvider, exceptions, factory).
"""

from __future__ import annotations

import json

import pytest
from app.services.ai.base import AIRequest, AIResponse, TokenUsage
from app.services.ai.exceptions import AISchemaParseError
from app.services.ai.factory import create_ai_provider, get_ai_provider
from app.services.ai.groq_provider import GroqProvider
from pydantic import BaseModel


class SampleLegalOutput(BaseModel):
    caseType: str
    relevantSections: list[str]


def test_ai_request_and_response_dtos() -> None:
    req = AIRequest(
        prompt="Analyze Section 438 CrPC",
        system_prompt="You are a legal assistant",
        temperature=0.2,
        response_format="json_object",
    )
    assert req.prompt == "Analyze Section 438 CrPC"
    assert req.response_format == "json_object"

    resp = AIResponse(
        content=json.dumps({"caseType": "Criminal Bail", "relevantSections": ["Section 438 CrPC"]}),
        model="llama-3.3-70b-versatile",
        provider="groq",
        usage=TokenUsage(prompt_tokens=10, completion_tokens=20, total_tokens=30),
    )
    assert resp.model == "llama-3.3-70b-versatile"
    assert resp.usage.total_tokens == 30

    parsed_json = resp.parse_as_json()
    assert parsed_json["caseType"] == "Criminal Bail"

    model_inst = resp.parse_as_model(SampleLegalOutput)
    assert isinstance(model_inst, SampleLegalOutput)
    assert model_inst.caseType == "Criminal Bail"
    assert model_inst.relevantSections == ["Section 438 CrPC"]


def test_ai_response_parse_error() -> None:
    resp = AIResponse(
        content="Invalid JSON String {{",
        model="llama-3.3-70b-versatile",
        provider="groq",
    )
    with pytest.raises(AISchemaParseError) as exc_info:
        resp.parse_as_json()
    assert "Failed to parse LLM response as JSON" in exc_info.value.message


def test_ai_factory() -> None:
    provider = create_ai_provider("groq")
    assert isinstance(provider, GroqProvider)
    assert provider.provider_name == "groq"

    dep_provider = get_ai_provider()
    assert isinstance(dep_provider, GroqProvider)


@pytest.mark.asyncio
async def test_groq_provider_initialization() -> None:
    provider = GroqProvider(api_key="gsk_test_key_12345")
    assert provider.api_key == "gsk_test_key_12345"
    assert provider.primary_model == "llama-3.3-70b-versatile"
    assert provider.fallback_model == "llama-3.1-8b-instant"


@pytest.mark.asyncio
async def test_gemini_provider_initialization() -> None:
    from app.services.ai.gemini_provider import GeminiProvider
    provider = GeminiProvider(api_key="test_gemini_key_12345")
    assert provider.api_key == "test_gemini_key_12345"
    assert provider.primary_model == "gemini-3.1-flash-lite"
    assert provider.is_configured() is True


@pytest.mark.asyncio
async def test_chained_provider() -> None:
    from app.services.ai.chained_provider import ChainedAIProvider
    p1 = GroqProvider(api_key="key1")
    p2 = GroqProvider(api_key="key2")
    chained = ChainedAIProvider([p1, p2])
    assert chained.provider_name == "chained[groq+groq]"
    assert chained.primary_provider == p1

