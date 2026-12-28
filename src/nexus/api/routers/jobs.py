"""
jobs.py

Long simulations. Submitting one returns straight away with a job id, and
the worker (python -m nexus.jobs) does the work.
"""

from __future__ import annotations

from math import comb

from arq.connections import ArqRedis
from arq.jobs import Job, JobStatus
from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.api.deps import require_role
from nexus.api.schemas.jobs import (
    FailureSweepRequest,
    JobAccepted,
    JobState,
    JobStatusResponse,
    SweepResult,
)
from nexus.core.config import get_settings
from nexus.core.rbac import Role
from nexus.db.session import get_db
from nexus.graph.exceptions import NodeNotFoundError
from nexus.jobs.queue import QUEUE_NAME, SWEEP_JOB, deserialize
from nexus.repositories import graph_repository as repo

router = APIRouter(
    prefix="/jobs", tags=["jobs"], dependencies=[Depends(require_role(Role.VIEWER))]
)


def get_queue(request: Request) -> ArqRedis:
    redis: ArqRedis | None = request.app.state.redis
    if redis is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Background jobs need Redis. Set REDIS_URL.",
        )
    return redis


@router.post(
    "/failure-sweep", response_model=JobAccepted, status_code=status.HTTP_202_ACCEPTED
)
async def submit_failure_sweep(
    payload: FailureSweepRequest,
    response: Response,
    session: AsyncSession = Depends(get_db),
    queue: ArqRedis = Depends(get_queue),
) -> JobAccepted:
    settings = get_settings()

    node_ids = None
    if payload.node_ids is None:
        node_count = await repo.count_nodes(session)
    else:
        node_ids = list(dict.fromkeys(payload.node_ids))
        node_count = len(node_ids)
        missing = set(node_ids) - await repo.find_existing_ids(session, node_ids)
        if missing:
            raise NodeNotFoundError(f"Node '{min(missing)}' does not exist.")

    scenarios = comb(node_count, payload.failures_at_once)
    if not 1 <= scenarios <= settings.max_sweep_scenarios:
        raise HTTPException(
            status_code=422,
            detail=f"This sweep has {scenarios} scenarios. "
            f"It must have between 1 and {settings.max_sweep_scenarios}.",
        )

    if await queue.zcard(QUEUE_NAME) >= settings.max_queued_jobs:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many jobs are waiting. Try again soon.",
            headers={"Retry-After": "30"},
        )

    job = await queue.enqueue_job(
        SWEEP_JOB,
        node_ids=node_ids,
        failures_at_once=payload.failures_at_once,
        dependency_types=payload.dependency_types,
        top=payload.top,
    )
    assert job is not None  # only None when a caller picks a job id that is already taken

    status_url = f"/jobs/{job.job_id}"
    response.headers["Location"] = status_url
    return JobAccepted(job_id=job.job_id, status_url=status_url, scenarios=scenarios)


@router.get("/{job_id}", response_model=JobStatusResponse)
async def job_status(job_id: str, queue: ArqRedis = Depends(get_queue)) -> JobStatusResponse:
    job = Job(job_id, queue, _queue_name=QUEUE_NAME, _deserializer=deserialize)

    # State before result: a job that finishes in between is then still found below.
    state = await job.status()
    done = await job.result_info()
    if done is not None:
        return JobStatusResponse(
            job_id=job_id,
            status=JobState.FINISHED if done.success else JobState.FAILED,
            queued_at=done.enqueue_time,
            started_at=done.start_time,
            finished_at=done.finish_time,
            result=SweepResult.model_validate(done.result) if done.success else None,
            error=None if done.success else str(done.result),
        )

    if state in (JobStatus.not_found, JobStatus.complete):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Job '{job_id}' does not exist or its result has expired.",
        )
    queued = await job.info()
    return JobStatusResponse(
        job_id=job_id,
        status=JobState.RUNNING if state is JobStatus.in_progress else JobState.QUEUED,
        queued_at=queued.enqueue_time if queued else None,
    )
