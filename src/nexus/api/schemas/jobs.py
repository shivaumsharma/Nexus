from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from nexus.graph.edge import DependencyType


class FailureSweepRequest(BaseModel):
    node_ids: Annotated[list[str], Field(min_length=1, max_length=10_000)] | None = Field(
        default=None, description="Nodes to fail in turn. Leave out for every node in the graph."
    )
    failures_at_once: Literal[1, 2] = Field(
        default=1, description="1 fails each node alone, 2 fails every pair of nodes."
    )
    dependency_types: list[DependencyType] | None = None
    top: int = Field(default=20, ge=1, le=500, description="How many of the worst to return.")


class JobState(StrEnum):
    QUEUED = "queued"
    RUNNING = "running"
    FINISHED = "finished"
    FAILED = "failed"


class JobAccepted(BaseModel):
    job_id: str
    status_url: str
    scenarios: int


class SweepScenario(BaseModel):
    failed_node_ids: list[str]
    total_impacted: int
    max_depth: int


class SweepResult(BaseModel):
    scenarios_run: int
    worst: list[SweepScenario]


class JobStatusResponse(BaseModel):
    job_id: str
    status: JobState
    queued_at: datetime | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    result: SweepResult | None = None
    error: str | None = None
