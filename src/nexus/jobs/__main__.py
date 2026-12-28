"""
Starts the background worker:

    python -m nexus.jobs
"""

from __future__ import annotations

from typing import Any

from arq.connections import RedisSettings
from arq.worker import create_worker, func

from nexus.core.config import get_settings
from nexus.core.log_config import configure_logging
from nexus.jobs.queue import QUEUE_NAME, SWEEP_JOB, deserialize, serialize
from nexus.jobs.tasks import failure_sweep


async def _startup(ctx: dict[str, Any]) -> None:
    from nexus.db.session import AsyncSessionLocal

    ctx["sessionmaker"] = AsyncSessionLocal


def main() -> None:
    configure_logging()
    settings = get_settings()
    if not settings.redis_url:
        raise SystemExit("Set REDIS_URL to run the worker.")

    worker = create_worker(
        {
            "functions": [func(failure_sweep, name=SWEEP_JOB)],
            "queue_name": QUEUE_NAME,
            "redis_settings": RedisSettings.from_dsn(settings.redis_url),
            "on_startup": _startup,
            # One at a time, since each job already uses several processes.
            # To run more jobs at once, start more workers.
            "max_jobs": 1,
            "job_timeout": settings.job_timeout_seconds,
            "keep_result": settings.job_result_ttl_seconds,
            "max_tries": 3,
            "job_serializer": serialize,
            "job_deserializer": deserialize,
        }
    )
    worker.run()


if __name__ == "__main__":
    main()
