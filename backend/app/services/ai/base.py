"""
AIProvider Abstract Base Class and Data Transfer Objects (DTOs).
"""

from __future__ import annotations

import json
from abc import ABC, abstractmethod
from typing import Any, TypeVar

from pydantic import BaseModel, Field

from app.services.ai.exceptions import AISchemaParseError

T = TypeVar("T", bound=BaseModel)


class TokenUsage(BaseModel):
    """Token consumption and cost tracking container."""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    estimated_cost_usd: float = 0.0  # Future cost tracking hook


class AIRequest(BaseModel):
    """Standardized input request for AI inference."""

    prompt: str = Field(min_length=1)
    system_prompt: str | None = None
    model: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    response_format: str | None = None  # e.g., "json_object"
    metadata: dict[str, Any] = Field(default_factory=dict)


class AIResponse(BaseModel):
    """Normalized response payload returned by AI providers."""

    content: str
    model: str
    provider: str
    usage: TokenUsage = Field(default_factory=TokenUsage)
    finish_reason: str = "stop"
    latency_ms: float = 0.0
    parsed_json: dict[str, Any] | None = None

    def parse_as_json(self) -> dict[str, Any]:
        """Parse raw content string as JSON dictionary."""
        if self.parsed_json is not None:
            return self.parsed_json
        try:
            parsed = json.loads(self.content)
            if not isinstance(parsed, dict):
                raise ValueError("Parsed JSON root is not a dictionary")
            return parsed
        except Exception as exc:
            raise AISchemaParseError(
                message=f"Failed to parse LLM response as JSON: {exc!s}",
                provider=self.provider,
                model=self.model,
                raw_error=exc,
            ) from exc

    def parse_as_model(self, model_cls: type[T]) -> T:
        """Parse raw content string into a Pydantic model instance."""
        json_data = self.parse_as_json()
        try:
            return model_cls.model_validate(json_data)
        except Exception as exc:
            cls_name = model_cls.__name__
            raise AISchemaParseError(
                message=f"Failed to validate response against Pydantic model {cls_name}: {exc!s}",
                provider=self.provider,
                model=self.model,
                raw_error=exc,
            ) from exc


class AIProvider(ABC):
    """Abstract Base Class for all AI Providers (Groq, OpenAI, Gemini, etc.)."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        """Return unique provider identifier."""

    @abstractmethod
    async def generate(self, request: AIRequest) -> AIResponse:
        """Generate unstructured text completion."""

    async def complete(self, request: AIRequest) -> AIResponse:
        """Convenience alias for generate."""
        return await self.generate(request)

    @abstractmethod
    async def generate_json(
        self,
        request: AIRequest,
        model_cls: type[T] | None = None,
    ) -> Any:  # noqa: ANN401
        """Generate structured JSON completion or validate against Pydantic model."""

    @abstractmethod
    async def health_check(self) -> bool:
        """Perform provider connectivity health check."""
