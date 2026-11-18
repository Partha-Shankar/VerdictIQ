"""
AI provider abstraction: request/response DTOs and the provider contract.

All providers speak the OpenAI Chat Completions format (Groq, OpenRouter, Cerebras,
Ollama and OpenAI all expose it), so one implementation covers every backend.
Supports plain prompts (legacy callers), multi-turn messages and tool calling.
"""

from __future__ import annotations

import json
import re
from abc import ABC, abstractmethod
from typing import Any, Literal, TypeVar

from pydantic import BaseModel, Field, model_validator

from app.services.ai.exceptions import AISchemaParseError

T = TypeVar("T", bound=BaseModel)

Role = Literal["system", "user", "assistant", "tool"]


class TokenUsage(BaseModel):
    """Token consumption for one completion."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0


class ToolCall(BaseModel):
    """A function call requested by the model."""

    id: str
    name: str
    arguments: str = "{}"  # raw JSON string as returned by the model

    def parsed_arguments(self) -> dict[str, Any]:
        """Parse arguments JSON; returns {} when the model sent invalid JSON."""
        try:
            value = json.loads(self.arguments or "{}")
            return value if isinstance(value, dict) else {}
        except json.JSONDecodeError:
            return {}


class ChatMessage(BaseModel):
    """One message in an OpenAI-format conversation."""

    role: Role
    content: str | None = None
    name: str | None = None
    tool_call_id: str | None = None
    tool_calls: list[ToolCall] = Field(default_factory=list)

    def to_openai(self) -> dict[str, Any]:
        msg: dict[str, Any] = {"role": self.role, "content": self.content or ""}
        if self.name and self.role != "tool":
            msg["name"] = self.name
        if self.tool_call_id:
            msg["tool_call_id"] = self.tool_call_id
        if self.tool_calls:
            msg["tool_calls"] = [
                {"id": tc.id, "type": "function", "function": {"name": tc.name, "arguments": tc.arguments}}
                for tc in self.tool_calls
            ]
            if not self.content:
                msg["content"] = None
        return msg


class ToolSpec(BaseModel):
    """A tool (function) the model may call. `parameters` is a JSON Schema object."""

    name: str
    description: str
    parameters: dict[str, Any] = Field(default_factory=lambda: {"type": "object", "properties": {}})

    def to_openai(self) -> dict[str, Any]:
        return {
            "type": "function",
            "function": {"name": self.name, "description": self.description, "parameters": self.parameters},
        }


class AIRequest(BaseModel):
    """
    Provider-agnostic completion request.

    Either `prompt` (+ optional `system_prompt`) or `messages` must be given.
    When both are present, `messages` wins and `system_prompt` is prepended if the
    conversation has no system message.
    """

    prompt: str | None = None
    system_prompt: str | None = None
    messages: list[ChatMessage] = Field(default_factory=list)
    tools: list[ToolSpec] = Field(default_factory=list)
    tool_choice: str | dict[str, Any] | None = None  # "auto" | "none" | "required" | {...}
    model: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    response_format: str | None = None  # "json_object"
    metadata: dict[str, Any] = Field(default_factory=dict)  # e.g. {"purpose": "court_memo"}

    @model_validator(mode="after")
    def _require_input(self) -> AIRequest:
        if not self.messages and not (self.prompt and self.prompt.strip()):
            raise ValueError("AIRequest requires a non-empty `prompt` or `messages`")
        return self

    def to_openai_messages(self) -> list[dict[str, Any]]:
        msgs: list[dict[str, Any]] = []
        if self.messages:
            if self.system_prompt and not any(m.role == "system" for m in self.messages):
                msgs.append({"role": "system", "content": self.system_prompt})
            msgs.extend(m.to_openai() for m in self.messages)
            return msgs
        if self.system_prompt:
            msgs.append({"role": "system", "content": self.system_prompt})
        msgs.append({"role": "user", "content": self.prompt or ""})
        return msgs


_THINK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
_FENCE_RE = re.compile(r"^```(?:json)?\s*|\s*```$", re.IGNORECASE)


def clean_model_text(text: str) -> str:
    """Strip reasoning blocks (<think>…</think>) that some open models emit."""
    return _THINK_RE.sub("", text or "").strip()


class AIResponse(BaseModel):
    """Normalized completion result."""

    content: str = ""
    model: str
    provider: str
    usage: TokenUsage = Field(default_factory=TokenUsage)
    finish_reason: str = "stop"
    latency_ms: float = 0.0
    tool_calls: list[ToolCall] = Field(default_factory=list)
    parsed_json: dict[str, Any] | None = None

    def parse_as_json(self) -> dict[str, Any]:
        """Parse content as a JSON object, tolerating code fences and surrounding prose."""
        if self.parsed_json is not None:
            return self.parsed_json
        raw = _FENCE_RE.sub("", clean_model_text(self.content).strip())
        candidates = [raw]
        start, end = raw.find("{"), raw.rfind("}")
        if start != -1 and end > start:
            candidates.append(raw[start : end + 1])
        last_exc: Exception | None = None
        for cand in candidates:
            try:
                parsed = json.loads(cand)
                if isinstance(parsed, dict):
                    self.parsed_json = parsed
                    return parsed
                last_exc = ValueError("JSON root is not an object")
            except json.JSONDecodeError as exc:
                last_exc = exc
        raise AISchemaParseError(
            message=f"Failed to parse LLM response as JSON: {last_exc!s}",
            provider=self.provider,
            model=self.model,
            raw_error=last_exc,
        )

    def parse_as_model(self, model_cls: type[T]) -> T:
        data = self.parse_as_json()
        try:
            return model_cls.model_validate(data)
        except Exception as exc:
            raise AISchemaParseError(
                message=f"Response does not match {model_cls.__name__}: {exc!s}",
                provider=self.provider,
                model=self.model,
                raw_error=exc,
            ) from exc


class AIProvider(ABC):
    """Contract every LLM backend implements."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Unique provider identifier, e.g. 'groq'."""

    def is_configured(self) -> bool:
        """True when the provider has the credentials/endpoint it needs."""
        return True

    @abstractmethod
    async def generate(self, request: AIRequest) -> AIResponse:
        """Run one chat completion (may return tool_calls instead of content)."""

    async def complete(self, request: AIRequest) -> AIResponse:
        return await self.generate(request)

    async def generate_json(self, request: AIRequest, model_cls: type[T] | None = None) -> Any:  # noqa: ANN401
        """Run a JSON-mode completion and parse it (optionally into a Pydantic model)."""
        json_request = request.model_copy(update={"response_format": "json_object"})
        response = await self.generate(json_request)
        return response.parse_as_model(model_cls) if model_cls else response.parse_as_json()

    @abstractmethod
    async def health_check(self) -> bool:
        """Cheap connectivity/auth check."""
