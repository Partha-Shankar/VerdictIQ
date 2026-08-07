"""
Redis connection management and async client initialization.
Uses redis.asyncio ConnectionPool with automatic reconnection.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator

from redis.asyncio import ConnectionPool, Redis

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Global connection pool singleton
_redis_pool: ConnectionPool | None = None


def get_redis_pool() -> ConnectionPool:
    """Return or initialize the Redis connection pool."""
    global _redis_pool
    if _redis_pool is None:
        logger.info("Initializing Redis connection pool", url=settings.redis_url)
        _redis_pool = ConnectionPool.from_url(
            settings.redis_url,
            max_connections=20,
            decode_responses=True,        # Return str instead of bytes
            socket_timeout=5.0,
            socket_connect_timeout=5.0,
            retry_on_timeout=True,
        )
    return _redis_pool


async def init_redis() -> None:
    """Initialize Redis connection pool on startup and test connectivity."""
    pool = get_redis_pool()
    client = Redis(connection_pool=pool)
    try:
        await client.ping()
        logger.info("Redis connected successfully")
    except Exception as exc:
        logger.error("Failed to connect to Redis", error=str(exc))
        # Do not raise here if soft fallback (e.g. memory limiter) is permitted in dev
        if settings.is_production:
            raise


async def close_redis() -> None:
    """Close Redis connection pool on shutdown."""
    global _redis_pool
    if _redis_pool is not None:
        logger.info("Closing Redis connection pool")
        await _redis_pool.disconnect()
        _redis_pool = None


async def get_redis() -> AsyncGenerator[Redis, None]:
    """
    FastAPI dependency yielding an async Redis client from the pool.

    Usage:
        redis_client: Redis = Depends(get_redis)
    """
    pool = get_redis_pool()
    client = Redis(connection_pool=pool)
    try:
        yield client
    finally:
        await client.aclose()
