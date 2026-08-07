"""
CacheService — type-safe Redis caching utility with key prefixing,
JSON serialization, Pydantic model support, TTL management, and pattern deletion.
"""

from __future__ import annotations

import json
from typing import Any, TypeVar

from pydantic import BaseModel
from redis.asyncio import Redis

from app.core.logging import get_logger

logger = get_logger(__name__)

T = TypeVar("T", bound=BaseModel)

DEFAULT_KEY_PREFIX = "lawassist:"


class CacheService:
    """Production-grade Redis caching helper."""

    def __init__(self, redis_client: Redis, prefix: str = DEFAULT_KEY_PREFIX) -> None:
        self.redis = redis_client
        self.prefix = prefix

    def _make_key(self, key: str) -> str:
        if key.startswith(self.prefix):
            return key
        return f"{self.prefix}{key}"

    async def get(self, key: str) -> str | None:
        """Get raw string value from cache."""
        try:
            full_key = self._make_key(key)
            val: str | None = await self.redis.get(full_key)
            return val
        except Exception as exc:
            logger.warning("Cache get error", key=key, error=str(exc))
            return None

    async def set(self, key: str, value: str, ttl_seconds: int | None = None) -> bool:
        """Set raw string value in cache with optional TTL."""
        try:
            full_key = self._make_key(key)
            if ttl_seconds:
                await self.redis.setex(full_key, ttl_seconds, value)
            else:
                await self.redis.set(full_key, value)
            return True
        except Exception as exc:
            logger.warning("Cache set error", key=key, error=str(exc))
            return False

    async def get_json(self, key: str, model_cls: type[T] | None = None) -> Any:  # noqa: ANN401
        """Get and deserialize JSON from cache, optionally instantiating a Pydantic model."""
        raw_val = await self.get(key)
        if raw_val is None:
            return None
        try:
            parsed = json.loads(raw_val)
            if model_cls is not None:
                if isinstance(parsed, list):
                    return [model_cls.model_validate(item) for item in parsed]
                return model_cls.model_validate(parsed)
            return parsed
        except Exception as exc:
            logger.warning("Cache json parse error", key=key, error=str(exc))
            return None

    async def set_json(
        self,
        key: str,
        value: Any,  # noqa: ANN401
        ttl_seconds: int | None = None,
    ) -> bool:
        """Serialize dict/Pydantic model to JSON and store in cache."""
        try:
            if isinstance(value, BaseModel):
                data_str = value.model_dump_json()
            elif isinstance(value, list) and value and isinstance(value[0], BaseModel):
                data_str = json.dumps([item.model_dump() for item in value])
            else:
                data_str = json.dumps(value)
            return await self.set(key, data_str, ttl_seconds=ttl_seconds)
        except Exception as exc:
            logger.warning("Cache json set error", key=key, error=str(exc))
            return False

    async def delete(self, key: str) -> bool:
        """Delete a single key from cache."""
        try:
            full_key = self._make_key(key)
            res = await self.redis.delete(full_key)
            return bool(res > 0)
        except Exception as exc:
            logger.warning("Cache delete error", key=key, error=str(exc))
            return False

    async def delete_pattern(self, pattern: str) -> int:
        """Delete all keys matching a pattern (e.g. 'research:*')."""
        try:
            search_pattern = self._make_key(pattern)
            keys = await self.redis.keys(search_pattern)
            if not keys:
                return 0
            deleted_count = await self.redis.delete(*keys)
            return int(deleted_count)
        except Exception as exc:
            logger.warning("Cache pattern delete error", pattern=pattern, error=str(exc))
            return 0

    async def ping(self) -> bool:
        """Ping Redis server to verify connectivity."""
        try:
            return bool(await self.redis.ping())
        except Exception:
            return False
