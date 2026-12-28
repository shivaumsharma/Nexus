"""
queue.py

The Redis connection shared by the API and the worker, and the format of
what they exchange. Jobs are stored as JSON rather than arq's default
pickle, so reading from Redis can never run code.
"""

from __future__ import annotations

import asyncio
import json
from typing import Any

from arq.connections import ArqRedis
from redis.asyncio import ConnectionPool

from nexus.graph.exceptions import GraphError

QUEUE_NAME = "nexus:jobs"
SWEEP_JOB = "failure_sweep"


def _encode_error(value: Any) -> str:
    """arq stores a failed job's exception as its result. Keep only what a user may see."""

    if isinstance(value, GraphError):
        return str(value)
    if isinstance(value, (TimeoutError, asyncio.CancelledError)):
        return "The job took too long and was stopped."
    return "The job failed unexpectedly. See the worker log."


def serialize(value: dict[str, Any]) -> bytes:
    return json.dumps(value, default=_encode_error).encode()


def deserialize(value: bytes) -> dict[str, Any]:
    return json.loads(value)


def build_redis(pool: ConnectionPool) -> ArqRedis:
    return ArqRedis(
        pool,
        job_serializer=serialize,
        job_deserializer=deserialize,
        default_queue_name=QUEUE_NAME,
    )


def connect(redis_url: str) -> ArqRedis:
    """Short timeouts: a slow Redis must not slow down the API. Connects on first use."""

    return build_redis(
        ConnectionPool.from_url(redis_url, socket_timeout=0.5, socket_connect_timeout=0.5)
    )
