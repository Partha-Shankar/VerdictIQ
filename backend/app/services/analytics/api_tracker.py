"""
API Usage Analytics Tracker.
Tracks call counters, token usage, latency metrics, and call history for Groq AI
and Indian Kanoon APIs.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class ApiTracker:
    """In-memory and Redis-backed API usage counter service."""

    def __init__(self) -> None:
        # LLM counters (all providers). Counters start at zero — real telemetry only.
        self._groq_total: int = 0
        self._groq_success: int = 0
        self._groq_failed: int = 0
        self._groq_prompt_tokens: int = 0
        self._groq_completion_tokens: int = 0
        self._groq_cost: float = 0.0
        self._groq_history: list[dict[str, Any]] = []
        self._last_llm_model: str = ""

        # Indian Kanoon counters
        self._kanoon_total: int = 0
        self._kanoon_search: int = 0
        self._kanoon_doc: int = 0
        self._kanoon_success: int = 0
        self._kanoon_failed: int = 0
        self._kanoon_history: list[dict[str, Any]] = []

    def record_llm_call(
        self,
        provider: str,
        model: str,
        latency_ms: float,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        success: bool = True,
        purpose: str = "Legal reasoning",
    ) -> None:
        """Record one LLM API invocation (any OpenAI-compatible provider)."""
        self._groq_total += 1
        if success:
            self._groq_success += 1
            self._last_llm_model = f"{provider}:{model}"
        else:
            self._groq_failed += 1

        self._groq_prompt_tokens += prompt_tokens
        self._groq_completion_tokens += completion_tokens

        log_item = {
            "id": f"llm-{self._groq_total}",
            "timestamp": datetime.now(UTC).isoformat(),
            "model": f"{provider}:{model}",
            "latencyMs": round(latency_ms, 1),
            "tokens": prompt_tokens + completion_tokens,
            "status": "success" if success else "error",
            "purpose": purpose,
        }
        self._groq_history.insert(0, log_item)
        if len(self._groq_history) > 20:
            self._groq_history.pop()

    def record_kanoon_call(
        self,
        call_type: str,  # "search" or "document"
        query_or_doc_id: str,
        latency_ms: float,
        success: bool = True,
    ) -> None:
        """Record an Indian Kanoon REST API invocation."""
        self._kanoon_total += 1
        if call_type == "search":
            self._kanoon_search += 1
        else:
            self._kanoon_doc += 1

        if success:
            self._kanoon_success += 1
        else:
            self._kanoon_failed += 1

        log_item = {
            "id": f"kanoon-{self._kanoon_total}",
            "timestamp": datetime.now(UTC).isoformat(),
            "endpoint": "/search/" if call_type == "search" else f"/doc/{query_or_doc_id}/",
            "queryOrDocId": query_or_doc_id,
            "latencyMs": round(latency_ms, 1),
            "type": call_type,
            "status": "success" if success else "error",
        }
        self._kanoon_history.insert(0, log_item)
        if len(self._kanoon_history) > 20:
            self._kanoon_history.pop()

    def get_metrics(self) -> dict[str, Any]:
        """Return aggregated API usage metrics for dashboard and analytics page."""
        total_tokens = self._groq_prompt_tokens + self._groq_completion_tokens
        return {
            "groq": {
                "totalCalls": self._groq_total,
                "successfulCalls": self._groq_success,
                "failedCalls": self._groq_failed,
                "totalPromptTokens": self._groq_prompt_tokens,
                "totalCompletionTokens": self._groq_completion_tokens,
                "totalTokens": total_tokens,
                "estimatedCostUsd": round(self._groq_cost, 4),
                "primaryModel": self._last_llm_model or settings.llm_providers.split(",")[0],
                "fallbackModel": settings.llm_providers,
                "recentCalls": self._groq_history[:10],
            },
            "indianKanoon": {
                "totalCalls": self._kanoon_total,
                "searchCalls": self._kanoon_search,
                "documentCalls": self._kanoon_doc,
                "successfulCalls": self._kanoon_success,
                "failedCalls": self._kanoon_failed,
                "rateLimitMin": 30,
                "recentCalls": self._kanoon_history[:10],
            },
            "summary": {
                "totalApiCalls": self._groq_total + self._kanoon_total,
                "systemStatus": "healthy",
                "lastUpdated": datetime.now(UTC).isoformat(),
            },
        }


api_tracker = ApiTracker()
