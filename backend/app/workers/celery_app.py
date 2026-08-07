"""
Celery worker configuration and application instance.
"""

from __future__ import annotations

from typing import Any

from celery import Celery
from celery.signals import worker_ready, worker_shutdown

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

def _normalize_redis_url(url: str) -> str:
    """Ensure rediss:// URLs include ssl_cert_reqs for Celery redis transport."""
    if url.startswith("rediss://") and "ssl_cert_reqs" not in url:
        sep = "&" if "?" in url else "?"
        return f"{url}{sep}ssl_cert_reqs=CERT_NONE"
    return url


broker_url = _normalize_redis_url(settings.celery_broker_url)
result_backend = _normalize_redis_url(settings.celery_result_backend)

# ── Celery instance ────────────────────────────────────────── #
celery_app = Celery(
    "lawassist_worker",
    broker=broker_url,
    backend=result_backend,
    include=["app.workers.tasks"],
)

# ── Production Celery settings ────────────────────────────── #
celery_app.conf.update(
    # Serialization
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,

    # Result Backend
    result_expires=86400,                   # 24 hours
    result_persistent=True,

    # Task Execution & Routing
    task_track_started=True,
    task_time_limit=300,                    # Hard limit 5 minutes
    task_soft_time_limit=270,               # Soft limit 4.5 minutes
    worker_prefetch_multiplier=1,           # Reserve 1 task at a time for fair distribution
    worker_concurrency=4,                   # 4 concurrent worker threads per process

    # Task queues
    task_routes={
        "app.workers.tasks.process_research_pipeline_task": {"queue": "research_pipeline"},
        "*": {"queue": "default"},
    },

    # Redis Broker & Backend Transport Settings
    redis_backend_use_ssl=(
        {"ssl_cert_reqs": "none"}
        if settings.celery_result_backend.startswith("rediss://")
        else None
    ),
    broker_use_ssl=(
        {"ssl_cert_reqs": "none"}
        if settings.celery_broker_url.startswith("rediss://")
        else None
    ),
    broker_transport_options={
        "visibility_timeout": 3600,         # 1 hour
        "max_connections": 20,
    },
)


# ── Signals ────────────────────────────────────────────────── #
@worker_ready.connect  # type: ignore[misc]
def on_worker_ready(**_kwargs: Any) -> None:  # noqa: ANN401
    logger.info("Celery worker node ready", broker=settings.celery_broker_url)


@worker_shutdown.connect  # type: ignore[misc]
def on_worker_shutdown(**_kwargs: Any) -> None:  # noqa: ANN401
    logger.info("Celery worker node shutting down cleanly")
