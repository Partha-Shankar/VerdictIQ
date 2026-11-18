"""
Structured exception hierarchy for the AI Provider Abstraction layer.
"""

from __future__ import annotations

from typing import Any


class AIException(Exception):
    """Base exception for all AI provider errors."""

    def __init__(
        self,
        message: str,
        provider: str = "unknown",
        model: str | None = None,
        raw_error: Exception | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.provider = provider
        self.model = model
        self.raw_error = raw_error
        self.details = details or {}

    def __str__(self) -> str:
        return f"[{self.provider}:{self.model or 'default'}] {self.message}"


class AIProviderError(AIException):
    """Raised when an AI provider returns an internal error or unexpected HTTP status."""


class AIRateLimitError(AIException):
    """Raised when an AI provider rate limit or quota is exceeded (HTTP 429)."""


class AITimeoutError(AIException):
    """Raised when an AI request times out."""


class AIAuthenticationError(AIException):
    """Raised when API key or credentials are invalid (HTTP 401/403)."""


class AISchemaParseError(AIException):
    """Raised when LLM response content fails JSON or schema validation parsing."""


class AIUnavailableError(AIException):
    """
    Raised when no LLM provider could serve the request (none configured, or every
    provider in the chain failed). API layers translate this to HTTP 503 with an
    honest message — never to a fabricated "fallback" answer.
    """

    def __init__(
        self,
        message: str = "AI service is temporarily unavailable. Please try again shortly.",
        provider: str = "chain",
        attempts: list[dict[str, str]] | None = None,
    ) -> None:
        super().__init__(message=message, provider=provider, details={"attempts": attempts or []})
        self.attempts = attempts or []
