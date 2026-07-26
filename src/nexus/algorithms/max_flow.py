"""
max_flow.py

Maximum-flow / minimum-cut over a directed Graph, implemented from
scratch (Edmonds-Karp: Ford-Fulkerson with BFS-chosen augmenting
paths). Edge.weight is treated as that edge's capacity. By the
max-flow/min-cut theorem, the min cut's total capacity equals the max
flow, and its edges are exactly the bottleneck: the fewest/thinnest
connections a shock would have to sever to fully disconnect source_id
from sink_id.
"""

from __future__ import annotations

from collections import defaultdict, deque
from dataclasses import dataclass

from nexus.graph.edge import Edge
from nexus.graph.exceptions import NodeNotFoundError
from nexus.graph.graph import Graph


@dataclass(frozen=True, slots=True)
class MaxFlowResult:
    """Max flow value from source to sink, and the edges forming the min cut."""

    max_flow: float
    min_cut_edges: list[Edge]


def max_flow(graph: Graph, source_id: str, sink_id: str) -> MaxFlowResult:
    """
    Compute the maximum flow (and a corresponding minimum cut) from
    source_id to sink_id, treating Edge.weight as capacity. Parallel
    edges between the same pair of nodes have their capacities summed.

    Time complexity: O(V * E^2) -- Edmonds-Karp, at most O(V*E)
    augmenting paths each found by an O(E) BFS. Fine at the enterprise
    scale (hundreds to low thousands of nodes) Nexus targets.
    Space complexity: O(V + E) for the residual graph.
    """

    if not graph.has_node(source_id):
        raise NodeNotFoundError(f"Node '{source_id}' does not exist.")
    if not graph.has_node(sink_id):
        raise NodeNotFoundError(f"Node '{sink_id}' does not exist.")
    if source_id == sink_id:
        raise ValueError("source_id and sink_id must be different nodes.")

    residual: dict[str, dict[str, float]] = defaultdict(dict)
    for edge in graph.edges:
        residual[edge.source_id][edge.target_id] = (
            residual[edge.source_id].get(edge.target_id, 0.0) + edge.weight
        )
        residual[edge.target_id].setdefault(edge.source_id, 0.0)

    def find_augmenting_path() -> dict[str, str] | None:
        predecessor: dict[str, str] = {}
        visited: set[str] = {source_id}
        queue: deque[str] = deque([source_id])

        while queue:
            current = queue.popleft()
            if current == sink_id:
                return predecessor

            for neighbor, capacity in residual[current].items():
                if capacity > 0 and neighbor not in visited:
                    visited.add(neighbor)
                    predecessor[neighbor] = current
                    queue.append(neighbor)

        return None

    total_flow = 0.0
    while (predecessor := find_augmenting_path()) is not None:
        path_flow = float("inf")
        node = sink_id
        while node != source_id:
            prev = predecessor[node]
            path_flow = min(path_flow, residual[prev][node])
            node = prev

        node = sink_id
        while node != source_id:
            prev = predecessor[node]
            residual[prev][node] -= path_flow
            residual[node][prev] += path_flow
            node = prev

        total_flow += path_flow

    reachable: set[str] = {source_id}
    queue: deque[str] = deque([source_id])
    while queue:
        current = queue.popleft()
        for neighbor, capacity in residual[current].items():
            if capacity > 0 and neighbor not in reachable:
                reachable.add(neighbor)
                queue.append(neighbor)

    min_cut_edges = [
        edge
        for edge in graph.edges
        if edge.source_id in reachable and edge.target_id not in reachable
    ]

    return MaxFlowResult(max_flow=total_flow, min_cut_edges=min_cut_edges)
