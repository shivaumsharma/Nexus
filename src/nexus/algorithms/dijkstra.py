"""
dijkstra.py

Weighted shortest-path queries over a directed Graph, implemented from
scratch with only stdlib heapq. Unlike bfs.shortest_path (which counts
hops), this treats Edge.weight as a per-edge cost and finds the
minimum-total-cost path.
"""

from __future__ import annotations

import heapq
from dataclasses import dataclass

from nexus.graph.exceptions import NodeNotFoundError
from nexus.graph.graph import Graph


@dataclass(frozen=True, slots=True)
class WeightedPath:
    """A minimum-cost path (inclusive of both endpoints) and its total weight."""

    node_ids: list[str]
    total_cost: float


def dijkstra_shortest_path(graph: Graph, start_id: str, target_id: str) -> WeightedPath | None:
    """
    Return the minimum-total-weight path from start_id to target_id, or
    None if target_id is unreachable from start_id.

    Edge.weight is always > 0 (enforced by Edge.__post_init__), so
    there's no need to guard against negative weights.

    Time complexity: O((V + E) log V) -- a binary-heap Dijkstra.
    Space complexity: O(V).
    """

    if not graph.has_node(start_id):
        raise NodeNotFoundError(f"Node '{start_id}' does not exist.")
    if not graph.has_node(target_id):
        raise NodeNotFoundError(f"Node '{target_id}' does not exist.")

    if start_id == target_id:
        return WeightedPath(node_ids=[start_id], total_cost=0.0)

    best_cost: dict[str, float] = {start_id: 0.0}
    predecessor: dict[str, str] = {}
    visited: set[str] = set()
    heap: list[tuple[float, str]] = [(0.0, start_id)]

    while heap:
        cost, current = heapq.heappop(heap)

        if current in visited:
            continue
        visited.add(current)

        if current == target_id:
            path = [target_id]
            node = target_id
            while node != start_id:
                node = predecessor[node]
                path.append(node)
            path.reverse()
            return WeightedPath(node_ids=path, total_cost=cost)

        for edge in graph.get_edges_for_node(current):
            if edge.target_id in visited:
                continue

            new_cost = cost + edge.weight
            if new_cost < best_cost.get(edge.target_id, float("inf")):
                best_cost[edge.target_id] = new_cost
                predecessor[edge.target_id] = current
                heapq.heappush(heap, (new_cost, edge.target_id))

    return None
