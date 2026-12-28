"""
metrics.py

GET /metrics for Prometheus. It has no login, like most exporters, so keep
it on a private network or set METRICS_ENABLED=false. It exposes counts and
timings, never graph data.
"""

from __future__ import annotations

from fastapi import APIRouter, Request, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from redis.exceptions import RedisError

from nexus.core.metrics import QUEUE_DEPTH, REDIS_UP
from nexus.jobs.queue import QUEUE_NAME

router = APIRouter()


@router.get("/metrics", include_in_schema=False)
async def metrics(request: Request) -> Response:
    redis = request.app.state.redis
    try:
        depth = float("nan") if redis is None else float(await redis.zcard(QUEUE_NAME))
        REDIS_UP.set(redis is not None)
    except (RedisError, OSError):
        depth = float("nan")
        REDIS_UP.set(0)
    QUEUE_DEPTH.set(depth)
    return Response(generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})
