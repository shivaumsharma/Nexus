"""
cycle_detection.py

Directed-cycle detection via iterative three-color DFS (white = unvisited,
gray = on the current recursion path, black = fully processed). Iterative
so it scales to large graphs without hitting Python's recursion limit.
"""

from __future__ import annotations

from nexus.graph.graph import Graph

_WHITE, _GRAY, _BLACK = 0, 1, 2


def has_cycle(graph: Graph) -> bool:
    """
    Return True if graph contains at least one directed cycle.

    Time complexity: O(V + E).
    Space complexity: O(V).
    """

    return find_cycle(graph) is not None


def find_cycle(graph: Graph) -> list[str] | None:
    """
    Return one directed cycle (as a list of node ids where the first and
    last id are the same, closing the loop) if one exists, else None.

    Time complexity: O(V + E) -- each node is pushed/popped once and each
    edge is examined once; cycle reconstruction is a single O(V) scan of
    the current stack, performed at most once.
    Space complexity: O(V) -- for color map and the explicit DFS stack.
    """

    color: dict[str, int] = {node.id: _WHITE for node in graph.nodes}

    for start in graph.nodes:
        if color[start.id] != _WHITE:
            continue

        stack: list[tuple[str, int]] = [(start.id, 0)]
        color[start.id] = _GRAY

        while stack:
            node_id, edge_index = stack[-1]
            edges = graph.get_edges_for_node(node_id)

            if edge_index < len(edges):
                stack[-1] = (node_id, edge_index + 1)
                next_id = edges[edge_index].target_id

                if color[next_id] == _WHITE:
                    color[next_id] = _GRAY
                    stack.append((next_id, 0))
                elif color[next_id] == _GRAY:
                    cycle_start = next(
                        i for i, (nid, _) in enumerate(stack) if nid == next_id
                    )
                    cycle = [nid for nid, _ in stack[cycle_start:]]
                    cycle.append(next_id)
                    return cycle
                # black neighbors are already fully explored: no cycle there
            else:
                color[node_id] = _BLACK
                stack.pop()

    return None
