"""
Exceptions for Indian Kanoon Search & Retrieval Service.
"""

from __future__ import annotations

from typing import Any


class KanoonException(Exception):
    """Base exception for all Indian Kanoon API errors."""

    def __init__(
        self,
        message: str,
        status_code: int | None = None,
        raw_error: Exception | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.raw_error = raw_error
        self.details = details or {}

    def __str__(self) -> str:
        return f"[KanoonAPI:{self.status_code or 'error'}] {self.message}"


class KanoonAPIError(KanoonException):
    """Raised when Indian Kanoon API returns a server error or unexpected HTTP status."""


class KanoonRateLimitError(KanoonException):
    """Raised when Indian Kanoon API rate limit is hit (HTTP 429 / 30 requests per minute)."""


class KanoonNotFoundError(KanoonException):
    """Raised when a judgment document ID is not found (HTTP 404)."""


class KanoonTimeoutError(KanoonException):
    """Raised when an Indian Kanoon API request times out."""
