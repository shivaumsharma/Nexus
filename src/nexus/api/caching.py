"""
caching.py

Serves a graph query from the result cache, or computes and stores it. The
X-Cache response header says which happened.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from typing import Any

from fastapi import Request, Response
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.core.cache import ResultCache, cache_key
from nexus.core.metrics import CACHE_REQUESTS
from nexus.repositories.graph_repository import get_graph_version


async def cached_response(
    request: Request,
    session: AsyncSession,
    query: str,
    params: dict[str, Any],
    compute: Callable[[], Awaitable[BaseModel]],
) -> Response:
    cache: ResultCache = request.app.state.cache

    # Read the version before loading the graph. If a write lands in between, the
    # result is stored under the old version, which nobody asks for any more.
    version = await get_graph_version(session) if cache.available else None
    key = cache_key(query, version, params) if version else None

    async def render() -> bytes:
        return (await compute()).model_dump_json().encode()

    body, status = await cache.get_or_compute(key, render)
    CACHE_REQUESTS.labels(query, status.value).inc()
    return Response(body, media_type="application/json", headers={"X-Cache": status.value})
