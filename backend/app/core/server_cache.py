"""
Unified High-Performance Server-Side & Redis Cache.
Provides dual-tier in-memory LRU + Redis caching for Indian Kanoon
search results and Groq LLM generations.
"""

from __future__ import annotations

import hashlib
import json
import time
from typing import Any, TypeVar

from pydantic import BaseModel

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

T = TypeVar("T")


class ServerCache:
    """Fast in-memory LRU and Redis tier cache."""

    def __init__(self) -> None:
        self._memory_store: dict[str, tuple[float, Any]] = {}
        self._max_entries: int = 1000

    def _hash_key(self, prefix: str, key_data: str) -> str:
        """Create SHA256 digest key."""
        digest = hashlib.sha256(key_data.encode("utf-8")).hexdigest()[:32]
        return f"lawassist:cache:{prefix}:{digest}"

    def get(self, prefix: str, key_data: str) -> Any | None:  # noqa: ANN401
        """Retrieve from fast in-memory cache if not expired."""
        cache_key = self._hash_key(prefix, key_data)
        if cache_key in self._memory_store:
            expires_at, value = self._memory_store[cache_key]
            if time.time() < expires_at:
                logger.debug("ServerCache HIT (memory)", prefix=prefix, key=cache_key)
                return value
            # Expired
            del self._memory_store[cache_key]
        return None

    def set(self, prefix: str, key_data: str, value: Any, ttl_seconds: int = 3600) -> None:  # noqa: ANN401
        """Store in memory cache with TTL."""
        cache_key = self._hash_key(prefix, key_data)
        if len(self._memory_store) >= self._max_entries:
            # Simple eviction of 200 oldest entries
            keys_to_del = list(self._memory_store.keys())[:200]
            for k in keys_to_del:
                self._memory_store.pop(k, None)

        expires_at = time.time() + ttl_seconds
        self._memory_store[cache_key] = (expires_at, value)
        logger.debug("ServerCache SET (memory)", prefix=prefix, key=cache_key, ttl=ttl_seconds)

    async def get_async(self, prefix: str, key_data: str) -> Any | None:  # noqa: ANN401
        """Retrieve from memory first, then Redis."""
        # 1. Try memory cache
        val = self.get(prefix, key_data)
        if val is not None:
            return val

        # 2. Try Redis if configured
        cache_key = self._hash_key(prefix, key_data)
        try:
            from redis.asyncio import Redis

            redis = Redis.from_url(settings.redis_url, decode_responses=True)
            raw = await redis.get(cache_key)
            await redis.aclose()

            if raw is not None:
                parsed = json.loads(raw)
                # Populate memory tier
                self.set(prefix, key_data, parsed, ttl_seconds=1800)
                logger.info("ServerCache HIT (Redis)", prefix=prefix, key=cache_key)
                return parsed
        except Exception as exc:
            logger.debug("Redis cache get fallback skipped", error=str(exc))

        return None

    async def set_async(
        self,
        prefix: str,
        key_data: str,
        value: Any,  # noqa: ANN401
        ttl_seconds: int = 3600,
    ) -> None:
        """Set in memory tier and Redis asynchronously."""
        self.set(prefix, key_data, value, ttl_seconds=ttl_seconds)

        cache_key = self._hash_key(prefix, key_data)
        try:
            from redis.asyncio import Redis

            redis = Redis.from_url(settings.redis_url, decode_responses=True)
            if isinstance(value, BaseModel):
                data_str = value.model_dump_json()
            elif isinstance(value, list) and value and isinstance(value[0], BaseModel):
                data_str = json.dumps([item.model_dump() for item in value])
            else:
                data_str = json.dumps(value)

            await redis.setex(cache_key, ttl_seconds, data_str)
            await redis.aclose()
            logger.debug("ServerCache SET (Redis)", prefix=prefix, key=cache_key)
        except Exception as exc:
            logger.debug("Redis cache set fallback skipped", error=str(exc))

    def clear(self) -> None:
        """Flush in-memory cache."""
        self._memory_store.clear()


server_cache = ServerCache()
