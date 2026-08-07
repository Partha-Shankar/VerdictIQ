"""
Unit tests for Celery worker configuration and task routing.
"""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

from app.workers.celery_app import celery_app
from app.workers.tasks import process_research_pipeline_task


def test_celery_configuration() -> None:
    assert celery_app.conf.task_serializer == "json"
    assert celery_app.conf.result_serializer == "json"
    assert celery_app.conf.timezone == "UTC"
    assert celery_app.conf.task_track_started is True
    assert "app.workers.tasks.process_research_pipeline_task" in celery_app.conf.task_routes


@patch("app.workers.tasks.run_async_pipeline", new_callable=AsyncMock)
def test_process_research_pipeline_task_execution(mock_pipeline: AsyncMock) -> None:
    mock_pipeline.return_value = {
        "status": "complete",
        "sessionId": "session-test-uuid-1234",
        "judgmentCount": 5,
    }
    result = process_research_pipeline_task("session-test-uuid-1234")
    assert result["status"] == "complete"
    assert result["sessionId"] == "session-test-uuid-1234"
    mock_pipeline.assert_called_once_with("session-test-uuid-1234")
