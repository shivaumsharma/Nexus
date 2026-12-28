import asyncio

import pytest
from fakeredis import FakeAsyncRedis
from redis.exceptions import ConnectionError as RedisConnectionError

from nexus.core.cache import CacheStatus, ResultCache


async def test_simultaneous_misses_compute_once() -> None:
    cache = ResultCache(FakeAsyncRedis())
    calls = 0

    async def compute() -> bytes:
        nonlocal calls
        calls += 1
        await asyncio.sleep(0.02)
        return b"answer"

    results = await asyncio.gather(*(cache.get_or_compute("k", compute) for _ in range(20)))

    assert calls == 1
    assert {body for body, _ in results} == {b"answer"}
    assert [status for _, status in results].count(CacheStatus.MISS) == 1


async def test_cancelled_request_does_not_take_the_others_with_it() -> None:
    cache = ResultCache(FakeAsyncRedis())
    started = asyncio.Event()

    async def slow() -> bytes:
        started.set()
        await asyncio.sleep(60)
        return b"never"

    async def quick() -> bytes:
        return b"answer"

    first = asyncio.create_task(cache.get_or_compute("k", slow))
    await started.wait()
    second = asyncio.create_task(cache.get_or_compute("k", quick))
    await asyncio.sleep(0)
    first.cancel()

    assert await asyncio.wait_for(second, 2) == (b"answer", CacheStatus.MISS)


async def test_failed_computation_reaches_the_caller_and_is_not_stored() -> None:
    cache = ResultCache(FakeAsyncRedis())

    async def broken() -> bytes:
        raise ValueError("no")

    async def fixed() -> bytes:
        return b"answer"

    with pytest.raises(ValueError):
        await cache.get_or_compute("k", broken)
    assert await cache.get_or_compute("k", fixed) == (b"answer", CacheStatus.MISS)


async def test_waiting_requests_run_side_by_side_once_redis_goes_away() -> None:
    class DiesOnWrite(FakeAsyncRedis):
        async def set(self, *args, **kwargs):
            raise RedisConnectionError("down")

    cache = ResultCache(DiesOnWrite())
    running = most_at_once = 0

    async def compute() -> bytes:
        nonlocal running, most_at_once
        running += 1
        most_at_once = max(most_at_once, running)
        await asyncio.sleep(0.02)
        running -= 1
        return b"answer"

    results = await asyncio.gather(*(cache.get_or_compute("k", compute) for _ in range(10)))

    assert {body for body, _ in results} == {b"answer"}
    assert most_at_once == 9


async def test_cache_is_used_again_after_redis_recovers(monkeypatch) -> None:
    redis = FakeAsyncRedis()
    cache = ResultCache(redis)

    async def compute() -> bytes:
        return b"answer"

    cache._mark_down(RedisConnectionError("down"))
    assert (await cache.get_or_compute("k", compute))[1] is CacheStatus.BYPASS
    cache._down_until = 0
    assert (await cache.get_or_compute("k", compute))[1] is CacheStatus.MISS
    assert (await cache.get_or_compute("k", compute))[1] is CacheStatus.HIT
