from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field

from nexus.graph.edge import DependencyType, Edge
from nexus.graph.node import Node, NodeType


class NodeCreateRequest(BaseModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    node_type: NodeType
    metadata: dict[str, Any] = Field(default_factory=dict)


class NodeResponse(BaseModel):
    id: str
    name: str
    node_type: NodeType
    metadata: dict[str, Any]

    @classmethod
    def from_domain(cls, node: Node) -> NodeResponse:
        return cls(id=node.id, name=node.name, node_type=node.node_type, metadata=node.metadata)


class EdgeCreateRequest(BaseModel):
    source_id: str = Field(min_length=1)
    target_id: str = Field(min_length=1)
    dependency_type: DependencyType
    weight: float = 1.0


class EdgeResponse(BaseModel):
    source_id: str
    target_id: str
    dependency_type: DependencyType
    weight: float

    @classmethod
    def from_domain(cls, edge: Edge) -> EdgeResponse:
        return cls(
            source_id=edge.source_id,
            target_id=edge.target_id,
            dependency_type=edge.dependency_type,
            weight=edge.weight,
        )


class ImportNode(BaseModel):
    id: str
    name: str
    node_type: str
    metadata: dict[str, Any] = Field(default_factory=dict)


class ImportEdge(BaseModel):
    source_id: str
    target_id: str
    dependency_type: str
    weight: float = 1.0


class GraphImportRequest(BaseModel):
    """
    Only the shape is checked here. Types, weights and links between records
    are left to the validator, so it can report every problem at once.
    """

    nodes: list[ImportNode] = Field(min_length=1, max_length=10_000)
    edges: list[ImportEdge] = Field(default_factory=list, max_length=50_000)


class GraphImportResponse(BaseModel):
    nodes_added: int
    edges_added: int


class TraversalResponse(BaseModel):
    node_ids: list[str]


class ComponentsResponse(BaseModel):
    components: list[list[str]]


class CycleResponse(BaseModel):
    has_cycle: bool
    cycle: list[str] | None = None


class WeightedPathResponse(BaseModel):
    node_ids: list[str]
    total_cost: float


class MaxFlowResponse(BaseModel):
    source_id: str
    sink_id: str
    max_flow: float
    min_cut_edges: list[EdgeResponse]
