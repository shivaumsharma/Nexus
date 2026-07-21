"""
connected_components.py

Component analysis for a directed Graph:

- weakly_connected_components: components when edge direction is ignored
  (useful for "what is even in the same blast-radius universe" questions).
- strongly_connected_components: components where every node can reach
  every other node following edge direction (Tarjan's algorithm,
  implemented iteratively so it scales to large graphs).
"""

from __future__ import annotations

from collections import deque

from nexus.graph.graph import Graph


def weakly_connected_components(graph: Graph) -> list[list[str]]:
    """
    Return the graph's weakly connected components: groups of node ids
    that are connected when edges are treated as undirected.

    Time complexity: O(V + E).
    Space complexity: O(V).
    """

    visited: set[str] = set()
    components: list[list[str]] = []

    for node in graph.nodes:
        if node.id in visited:
            continue

        component: list[str] = []
        queue: deque[str] = deque([node.id])
        visited.add(node.id)

        while queue:
            current = queue.popleft()
            component.append(current)

            undirected_neighbors = [e.target_id for e in graph.get_edges_for_node(current)] + [
                e.source_id for e in graph.get_in_edges_for_node(current)
            ]

            for neighbor_id in undirected_neighbors:
                if neighbor_id not in visited:
                    visited.add(neighbor_id)
                    queue.append(neighbor_id)

        components.append(component)

    return components


def strongly_connected_components(graph: Graph) -> list[list[str]]:
    """
    Return the graph's strongly connected components using Tarjan's
    algorithm: groups of node ids where every node can reach every other
    node in the same group by following directed edges.

    Implemented iteratively (explicit call-stack simulation) rather than
    recursively so it does not hit Python's recursion limit on large
    graphs.

    Time complexity: O(V + E) -- each node is visited once and each edge
    is examined once.
    Space complexity: O(V) -- for the index/lowlink maps and the two
    stacks (DFS work stack + Tarjan's node stack).
    """

    index_of: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    on_stack: dict[str, bool] = {}
    tarjan_stack: list[str] = []
    components: list[list[str]] = []
    next_index = 0

    for start in graph.nodes:
        if start.id in index_of:
            continue

        work_stack: list[tuple[str, int]] = [(start.id, 0)]
        index_of[start.id] = next_index
        lowlink[start.id] = next_index
        next_index += 1
        tarjan_stack.append(start.id)
        on_stack[start.id] = True

        while work_stack:
            node_id, edge_index = work_stack[-1]
            edges = graph.get_edges_for_node(node_id)

            if edge_index < len(edges):
                work_stack[-1] = (node_id, edge_index + 1)
                successor = edges[edge_index].target_id

                if successor not in index_of:
                    index_of[successor] = next_index
                    lowlink[successor] = next_index
                    next_index += 1
                    tarjan_stack.append(successor)
                    on_stack[successor] = True
                    work_stack.append((successor, 0))
                elif on_stack.get(successor, False):
                    lowlink[node_id] = min(lowlink[node_id], index_of[successor])
            else:
                if lowlink[node_id] == index_of[node_id]:
                    component: list[str] = []
                    while True:
                        member = tarjan_stack.pop()
                        on_stack[member] = False
                        component.append(member)
                        if member == node_id:
                            break
                    components.append(component)

                work_stack.pop()
                if work_stack:
                    parent_id = work_stack[-1][0]
                    lowlink[parent_id] = min(lowlink[parent_id], lowlink[node_id])

    return components
