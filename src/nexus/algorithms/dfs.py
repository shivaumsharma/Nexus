"""
dfs.py

Depth-first traversal over a directed Graph. Implemented iteratively
(explicit stack) rather than via recursion so it doesn't blow Python's
recursion limit on large graphs (the benchmarking suite exercises up to
10,000 nodes).
"""

from __future__ import annotations

from nexus.graph.exceptions import NodeNotFoundError
from nexus.graph.graph import Graph


def dfs_preorder(graph: Graph, start_id: str) -> list[str]:
    """
    Return node ids in depth-first preorder (a node is emitted the
    moment it is first discovered) starting from start_id.

    Time complexity: O(V + E).
    Space complexity: O(V) -- for the visited set and explicit stack.
    """

    if not graph.has_node(start_id):
        raise NodeNotFoundError(f"Node '{start_id}' does not exist.")

    order: list[str] = []
    visited: set[str] = set()
    stack: list[str] = [start_id]

    while stack:
        current = stack.pop()
        if current in visited:
            continue

        visited.add(current)
        order.append(current)

        # Push neighbors in reverse so traversal order matches the
        # order edges were added (stack pops the last-pushed first).
        for edge in reversed(graph.get_edges_for_node(current)):
            if edge.target_id not in visited:
                stack.append(edge.target_id)

    return order


def dfs_postorder(graph: Graph, start_id: str) -> list[str]:
    """
    Return node ids in depth-first postorder (a node is emitted only
    after all of its descendants have been emitted) starting from
    start_id.

    Time complexity: O(V + E).
    Space complexity: O(V).
    """

    if not graph.has_node(start_id):
        raise NodeNotFoundError(f"Node '{start_id}' does not exist.")

    order: list[str] = []
    visited: set[str] = set()
    # Each stack frame is (node_id, iterator index into its edges).
    stack: list[tuple[str, int]] = [(start_id, 0)]
    visited.add(start_id)

    while stack:
        node_id, edge_index = stack[-1]
        edges = graph.get_edges_for_node(node_id)

        if edge_index < len(edges):
            stack[-1] = (node_id, edge_index + 1)
            next_id = edges[edge_index].target_id
            if next_id not in visited:
                visited.add(next_id)
                stack.append((next_id, 0))
        else:
            order.append(node_id)
            stack.pop()

    return order
