"""
Unit tests for Redis connection pool and CacheService.
Uses fakeredis / redis mock or async redis client fallback.
"""

from __future__ import annotations

import pytest
from app.services.cache_service import CacheService
from pydantic import BaseModel


class SampleModel(BaseModel):
    id: str
    name: str


class MockAsyncRedis:
    """In-memory async dictionary implementing essential Redis async interface for testing."""

    def __init__(self) -> None:
        self.store: dict[str, str] = {}
        self.ttls: dict[str, int] = {}

    async def get(self, key: str) -> str | None:
        return self.store.get(key)

    async def set(self, key: str, value: str) -> bool:
        self.store[key] = value
        return True

    async def setex(self, key: str, seconds: int, value: str) -> bool:
        self.store[key] = value
        self.ttls[key] = seconds
        return True

    async def delete(self, *keys: str) -> int:
        count = 0
        for k in keys:
            if k in self.store:
                del self.store[k]
                count += 1
        return count

    async def keys(self, pattern: str) -> list[str]:
        # Simple wildcard matcher for pattern ending with '*'
        prefix = pattern.rstrip("*")
        return [k for k in self.store if k.startswith(prefix)]

    async def ping(self) -> bool:
        return True


@pytest.mark.asyncio
async def test_cache_service_set_and_get() -> None:
    mock_redis = MockAsyncRedis()
    cache = CacheService(mock_redis, prefix="test:")  # type: ignore[arg-type]

    # Test basic string set and get
    ok = await cache.set("user_123", "Rajesh")
    assert ok is True
    val = await cache.get("user_123")
    assert val == "Rajesh"


@pytest.mark.asyncio
async def test_cache_service_json_serialization() -> None:
    mock_redis = MockAsyncRedis()
    cache = CacheService(mock_redis, prefix="test:")  # type: ignore[arg-type]

    sample = SampleModel(id="sample-1", name="Legal Research Test")

    # Store Pydantic model
    set_ok = await cache.set_json("sample_key", sample, ttl_seconds=300)
    assert set_ok is True

    # Retrieve and deserialize to Pydantic model
    retrieved = await cache.get_json("sample_key", model_cls=SampleModel)
    assert retrieved is not None
    assert isinstance(retrieved, SampleModel)
    assert retrieved.id == "sample-1"
    assert retrieved.name == "Legal Research Test"


@pytest.mark.asyncio
async def test_cache_service_delete_pattern() -> None:
    mock_redis = MockAsyncRedis()
    cache = CacheService(mock_redis, prefix="test:")  # type: ignore[arg-type]

    await cache.set("session:1", "data1")
    await cache.set("session:2", "data2")
    await cache.set("user:1", "data3")

    # Evict session pattern
    count = await cache.delete_pattern("session:*")
    assert count == 2
    assert await cache.get("session:1") is None
    assert await cache.get("session:2") is None
    assert await cache.get("user:1") == "data3"


@pytest.mark.asyncio
async def test_cache_service_ping() -> None:
    mock_redis = MockAsyncRedis()
    cache = CacheService(mock_redis, prefix="test:")  # type: ignore[arg-type]
    assert await cache.ping() is True
