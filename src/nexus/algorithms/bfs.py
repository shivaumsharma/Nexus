"""
bfs.py

Breadth-first traversal and unweighted shortest-path queries over a
directed Graph, implemented from scratch with only stdlib collections.
"""

from __future__ import annotations

from collections import deque

from nexus.graph.exceptions import NodeNotFoundError
from nexus.graph.graph import Graph


def bfs_traversal(graph: Graph, start_id: str) -> list[str]:
    """
    Return node ids in breadth-first order starting from start_id,
    following outgoing edges only.

    Time complexity: O(V + E) -- every node is enqueued at most once and
    every outgoing edge is examined at most once.
    Space complexity: O(V) -- for the visited set and the queue.
    """

    if not graph.has_node(start_id):
        raise NodeNotFoundError(f"Node '{start_id}' does not exist.")

    order: list[str] = []
    visited: set[str] = {start_id}
    queue: deque[str] = deque([start_id])

    while queue:
        current = queue.popleft()
        order.append(current)

        for edge in graph.get_edges_for_node(current):
            if edge.target_id not in visited:
                visited.add(edge.target_id)
                queue.append(edge.target_id)

    return order


def shortest_path(graph: Graph, start_id: str, target_id: str) -> list[str] | None:
    """
    Return the shortest unweighted path (list of node ids, inclusive of
    both endpoints) from start_id to target_id, or None if target_id is
    unreachable from start_id.

    Time complexity: O(V + E).
    Space complexity: O(V) -- for the visited set and the predecessor map.
    """

    if not graph.has_node(start_id):
        raise NodeNotFoundError(f"Node '{start_id}' does not exist.")
    if not graph.has_node(target_id):
        raise NodeNotFoundError(f"Node '{target_id}' does not exist.")

    if start_id == target_id:
        return [start_id]

    visited: set[str] = {start_id}
    predecessor: dict[str, str] = {}
    queue: deque[str] = deque([start_id])

    while queue:
        current = queue.popleft()

        for edge in graph.get_edges_for_node(current):
            if edge.target_id in visited:
                continue

            visited.add(edge.target_id)
            predecessor[edge.target_id] = current

            if edge.target_id == target_id:
                path = [target_id]
                node = target_id
                while node != start_id:
                    node = predecessor[node]
                    path.append(node)
                path.reverse()
                return path

            queue.append(edge.target_id)

    return None
