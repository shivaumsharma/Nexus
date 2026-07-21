"""
graph.py

Defines the Graph container used by the Nexus dependency graph engine.

Graph is a directed, weighted multigraph (parallel edges of different
DependencyType between the same two nodes are allowed) backed by an
adjacency-list representation with both forward and reverse indexes so
that both outgoing and incoming traversals are O(1) to look up.
"""

from __future__ import annotations

from collections import defaultdict

from nexus.graph.edge import DependencyType, Edge
from nexus.graph.exceptions import DuplicateNodeError, EdgeNotFoundError, NodeNotFoundError
from nexus.graph.node import Node
from nexus.graph.validators import (
    validate_edge_endpoints_exist,
    validate_no_duplicate_edge,
)


class Graph:
    """
    A directed, weighted graph of enterprise assets and their
    dependencies.
    """

    def __init__(self) -> None:
        self._nodes: dict[str, Node] = {}
        self._edges: list[Edge] = []
        self._adjacency: dict[str, list[Edge]] = defaultdict(list)
        self._reverse_adjacency: dict[str, list[Edge]] = defaultdict(list)

    # -- node operations ---------------------------------------------------

    def add_node(self, node: Node) -> None:
        """Add a node to the graph. O(1)."""

        if node.id in self._nodes:
            raise DuplicateNodeError(f"Node '{node.id}' already exists.")
        self._nodes[node.id] = node

    def remove_node(self, node_id: str) -> None:
        """
        Remove a node and every edge incident to it (incoming and
        outgoing). O(degree(node_id)).
        """

        if node_id not in self._nodes:
            raise NodeNotFoundError(f"Node '{node_id}' does not exist.")

        del self._nodes[node_id]

        incident = self._adjacency.pop(node_id, [])
        for edge in incident:
            self._reverse_adjacency[edge.target_id].remove(edge)
        self._edges = [e for e in self._edges if e not in incident]

        incoming = self._reverse_adjacency.pop(node_id, [])
        for edge in incoming:
            adj = self._adjacency.get(edge.source_id, [])
            if edge in adj:
                adj.remove(edge)
        self._edges = [e for e in self._edges if e not in incoming]

    def get_node(self, node_id: str) -> Node:
        """Return the node with the given id. O(1)."""

        try:
            return self._nodes[node_id]
        except KeyError as exc:
            raise NodeNotFoundError(f"Node '{node_id}' does not exist.") from exc

    def has_node(self, node_id: str) -> bool:
        """Return True if node_id exists in the graph. O(1)."""

        return node_id in self._nodes

    # -- edge operations -----------------------------------------------------

    def add_edge(self, edge: Edge) -> None:
        """Add a directed edge to the graph. O(out-degree(source_id))."""

        validate_edge_endpoints_exist(edge, self._nodes)
        # Only the source node's own outgoing edges can collide with this
        # one, so check against those rather than every edge in the graph
        # -- O(out-degree) instead of O(E) per insertion.
        validate_no_duplicate_edge(edge, self._adjacency.get(edge.source_id, []))

        self._edges.append(edge)
        self._adjacency[edge.source_id].append(edge)
        self._reverse_adjacency[edge.target_id].append(edge)

    def remove_edge(
        self,
        source_id: str,
        target_id: str,
        dependency_type: DependencyType | None = None,
    ) -> None:
        """
        Remove the edge(s) between source_id and target_id.

        If dependency_type is given, only that specific parallel edge is
        removed; otherwise all edges between the two nodes are removed.
        O(degree(source_id)).
        """

        matches = [
            e
            for e in self._adjacency.get(source_id, [])
            if e.target_id == target_id
            and (dependency_type is None or e.dependency_type == dependency_type)
        ]

        if not matches:
            raise EdgeNotFoundError(
                f"No edge from '{source_id}' to '{target_id}' exists."
            )

        for edge in matches:
            self._adjacency[source_id].remove(edge)
            self._reverse_adjacency[target_id].remove(edge)
            self._edges.remove(edge)

    def has_edge(
        self,
        source_id: str,
        target_id: str,
        dependency_type: DependencyType | None = None,
    ) -> bool:
        """Return True if an edge from source_id to target_id exists. O(degree(source_id))."""

        return any(
            e.target_id == target_id
            and (dependency_type is None or e.dependency_type == dependency_type)
            for e in self._adjacency.get(source_id, [])
        )

    def get_edges_for_node(self, node_id: str) -> list[Edge]:
        """Return outgoing edges for node_id. O(1) (returns a copy)."""

        if node_id not in self._nodes:
            raise NodeNotFoundError(f"Node '{node_id}' does not exist.")
        return list(self._adjacency.get(node_id, []))

    def get_in_edges_for_node(self, node_id: str) -> list[Edge]:
        """Return incoming edges for node_id. O(1) (returns a copy)."""

        if node_id not in self._nodes:
            raise NodeNotFoundError(f"Node '{node_id}' does not exist.")
        return list(self._reverse_adjacency.get(node_id, []))

    # -- traversal helpers ---------------------------------------------------

    def get_neighbors(self, node_id: str) -> list[Node]:
        """Return nodes directly reachable from node_id via an outgoing edge."""

        if node_id not in self._nodes:
            raise NodeNotFoundError(f"Node '{node_id}' does not exist.")

        return [self._nodes[edge.target_id] for edge in self._adjacency.get(node_id, [])]

    def in_neighbors(self, node_id: str) -> list[Node]:
        """Return nodes with a direct outgoing edge into node_id."""

        if node_id not in self._nodes:
            raise NodeNotFoundError(f"Node '{node_id}' does not exist.")

        return [self._nodes[edge.source_id] for edge in self._reverse_adjacency.get(node_id, [])]

    # -- collection protocol -------------------------------------------------

    @property
    def nodes(self) -> list[Node]:
        return list(self._nodes.values())

    @property
    def edges(self) -> list[Edge]:
        return self._edges.copy()

    def __len__(self) -> int:
        return len(self._nodes)

    def __contains__(self, node_id: str) -> bool:
        return node_id in self._nodes

    def __repr__(self) -> str:
        return f"Graph(nodes={len(self._nodes)}, edges={len(self._edges)})"
