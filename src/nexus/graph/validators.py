"""
validators.py

Shared validation helpers for the graph engine, kept separate from the
Node/Edge dataclasses and Graph container so validation rules that span
multiple entities (e.g. duplicate-edge checks) live in one place.
"""

from __future__ import annotations

from nexus.graph.edge import Edge
from nexus.graph.exceptions import DuplicateEdgeError, InvalidEdgeError, NodeNotFoundError
from nexus.graph.node import Node


def validate_node_exists(node_id: str, nodes: dict[str, Node]) -> None:
    """Raise NodeNotFoundError if node_id is not a key in nodes."""

    if node_id not in nodes:
        raise NodeNotFoundError(f"Node '{node_id}' does not exist.")


def validate_edge_endpoints_exist(edge: Edge, nodes: dict[str, Node]) -> None:
    """Raise NodeNotFoundError if either endpoint of edge is missing from nodes."""

    if edge.source_id not in nodes:
        raise NodeNotFoundError(f"Source node '{edge.source_id}' does not exist.")

    if edge.target_id not in nodes:
        raise NodeNotFoundError(f"Target node '{edge.target_id}' does not exist.")


def validate_no_duplicate_edge(edge: Edge, existing_edges: list[Edge]) -> None:
    """
    Raise DuplicateEdgeError if an edge with the same source, target, and
    dependency type already exists. Parallel edges of a *different*
    dependency type between the same two nodes are allowed.
    """

    for existing in existing_edges:
        if (
            existing.source_id == edge.source_id
            and existing.target_id == edge.target_id
            and existing.dependency_type == edge.dependency_type
        ):
            raise DuplicateEdgeError(
                f"Edge '{edge.source_id}' -[{edge.dependency_type.value}]-> "
                f"'{edge.target_id}' already exists."
            )


def validate_positive_weight(weight: float) -> None:
    """Raise InvalidEdgeError if weight is not strictly positive."""

    if weight <= 0:
        raise InvalidEdgeError("Edge weight must be greater than zero.")
