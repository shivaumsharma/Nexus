from __future__ import annotations

from pydantic import BaseModel

from nexus.graph.edge import DependencyType


class CascadingFailureRequest(BaseModel):
    failed_node_id: str
    dependency_types: list[DependencyType] | None = None


class FailureImpactResponse(BaseModel):
    node_id: str
    depth: int


class CascadingFailureResponse(BaseModel):
    failed_node_id: str
    total_impacted: int
    impacted: list[FailureImpactResponse]


class CompoundFailureRequest(BaseModel):
    failed_node_ids: list[str]
    dependency_types: list[DependencyType] | None = None


class CompoundFailureResponse(BaseModel):
    failed_node_ids: list[str]
    total_impacted: int
    impacted: list[FailureImpactResponse]
