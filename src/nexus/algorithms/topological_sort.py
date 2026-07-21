"""
topological_sort.py

Topological ordering of a directed acyclic Graph via Kahn's algorithm
(repeatedly removing zero in-degree nodes).
"""

from __future__ import annotations

from collections import deque

from nexus.graph.exceptions import GraphCycleError
from nexus.graph.graph import Graph


def topological_sort(graph: Graph) -> list[str]:
    """
    Return a topological ordering of node ids such that for every edge
    u -> v, u appears before v.

    Raises GraphCycleError if the graph contains a cycle (a topological
    order is only defined for DAGs).

    Time complexity: O(V + E) -- computing in-degrees is O(V + E), and
    each node/edge is processed exactly once while draining the queue.
    Space complexity: O(V) -- for the in-degree map and queue.
    """

    in_degree: dict[str, int] = {node.id: 0 for node in graph.nodes}
    for edge in graph.edges:
        in_degree[edge.target_id] += 1

    queue: deque[str] = deque(
        node_id for node_id, degree in in_degree.items() if degree == 0
    )

    order: list[str] = []

    while queue:
        current = queue.popleft()
        order.append(current)

        for edge in graph.get_edges_for_node(current):
            in_degree[edge.target_id] -= 1
            if in_degree[edge.target_id] == 0:
                queue.append(edge.target_id)

    if len(order) != len(graph):
        raise GraphCycleError(
            "Graph contains a cycle; topological sort is undefined."
        )

    return order
