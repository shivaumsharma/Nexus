"""
cache.py

Redis cache for finished query results. Redis is optional: if it is not
configured, or stops answering, callers get a freshly computed result.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import time
from collections.abc import Awaitable, Callable
from enum import StrEnum
from typing import Any
from weakref import WeakValueDictionary

from redis.asyncio import Redis
from redis.exceptions import RedisError

logger = logging.getLogger(__name__)

# After a Redis failure, skip it for this long so requests don't each wait for a timeout.
_RETRY_AFTER_SECONDS = 5.0


class CacheStatus(StrEnum):
    HIT = "hit"
    MISS = "miss"
    BYPASS = "bypass"


def cache_key(name: str, graph_version: str, params: dict[str, Any]) -> str:
    digest = hashlib.sha256(json.dumps(params, sort_keys=True).encode()).hexdigest()
    return f"nexus:cache:{graph_version}:{name}:{digest}"


class ResultCache:
    def __init__(self, redis: Redis | None, ttl_seconds: int = 300) -> None:
        self._redis = redis
        self._ttl_seconds = ttl_seconds
        self._down_until = 0.0
        self._locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()

    @property
    def available(self) -> bool:
        return self._redis is not None and time.monotonic() >= self._down_until

    async def get_or_compute(
        self, key: str | None, compute: Callable[[], Awaitable[bytes]]
    ) -> tuple[bytes, CacheStatus]:
        """
        Return the cached value for key, or compute and store it. Requests in
        this process that miss on the same key at once share one computation.
        A key of None always computes.
        """

        if key is None or not self.available:
            return await compute(), CacheStatus.BYPASS

        cached = await self._get(key)
        if cached is not None:
            return cached, CacheStatus.HIT

        lock = self._locks.setdefault(key, asyncio.Lock())
        async with lock:
            # Another request may have filled the key while this one waited.
            if self.available:
                cached = await self._get(key)
                if cached is not None:
                    return cached, CacheStatus.HIT
            if self.available:
                value = await compute()
                await self._set(key, value)
                return value, CacheStatus.MISS

        # Redis went away: don't queue behind the lock, nothing would be shared.
        return await compute(), CacheStatus.BYPASS

    async def _get(self, key: str) -> bytes | None:
        assert self._redis is not None
        try:
            return await self._redis.get(key)
        except (RedisError, OSError) as exc:
            self._mark_down(exc)
            return None

    async def _set(self, key: str, value: bytes) -> None:
        assert self._redis is not None
        try:
            await self._redis.set(key, value, ex=self._ttl_seconds)
        except (RedisError, OSError) as exc:
            self._mark_down(exc)

    def _mark_down(self, exc: Exception) -> None:
        self._down_until = time.monotonic() + _RETRY_AFTER_SECONDS
        logger.warning("Redis unavailable, skipping the cache", extra={"error": str(exc)})
