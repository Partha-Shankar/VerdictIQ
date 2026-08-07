"""
API Usage Analytics & Telemetry Endpoints.
Provides live counters for Groq AI API and Indian Kanoon REST API calls.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, status

from app.api.v1.deps import get_current_user
from app.models.user import User
from app.services.ai.base import AIRequest
from app.services.ai.factory import create_ai_provider
from app.services.analytics.api_tracker import api_tracker
from app.services.search.kanoon_service import IndianKanoonService

router = APIRouter(prefix="/analytics", tags=["Analytics & API Usage"])


@router.get(
    "/api-usage",
    status_code=status.HTTP_200_OK,
    summary="Get API call counters and telemetry for Groq AI & Indian Kanoon APIs",
)
async def get_api_usage(
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Return real-time usage statistics for Groq and Indian Kanoon APIs."""
    return api_tracker.get_metrics()


@router.post(
    "/test-call",
    status_code=status.HTTP_200_OK,
    summary="Trigger a test API invocation to update live metrics",
)
async def trigger_test_api_call(
    target: str = "all",  # "groq", "kanoon", or "all"
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    """Execute live test call to record new API telemetry metrics."""
    results: dict[str, Any] = {}

    if target in ["groq", "all"]:
        try:
            ai_provider = create_ai_provider("groq")
            req = AIRequest(
                prompt="Briefly list 2 key principles of Section 438 CrPC.",
                max_tokens=60,
            )
            res = await ai_provider.generate(req)
            results["groq"] = {
                "status": "success",
                "model": res.model,
                "latencyMs": round(res.latency_ms, 1),
                "totalTokens": res.usage.total_tokens if res.usage else 0,
            }
        except Exception as exc:
            results["groq"] = {"status": "error", "error": str(exc)}

    if target in ["kanoon", "all"]:
        try:
            kanoon_service = IndianKanoonService()
            search_res = await kanoon_service.search(query="anticipatory bail", pagenum=0)
            results["indianKanoon"] = {
                "status": "success",
                "resultsReturned": len(search_res),
            }
        except Exception as exc:
            results["indianKanoon"] = {"status": "error", "error": str(exc)}

    results["metrics"] = api_tracker.get_metrics()
    return results
