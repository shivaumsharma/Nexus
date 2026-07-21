"""
risk_analysis.py

Risk/criticality analysis over a directed dependency Graph.

Dependency edges point from a consumer to what it depends on
(source --[depends_on/uses/...]--> target), so if a node fails, the
nodes put at risk are its *ancestors*: everything that can reach it by
following edges backward. That backward-reachable set is a node's
"blast radius" -- the bigger it is, the more critical the node is to
the health of the system.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from nexus.graph.exceptions import NodeNotFoundError
from nexus.graph.graph import Graph


def compute_blast_radius(graph: Graph, node_id: str) -> set[str]:
    """
    Return the set of node ids that transitively depend on node_id
    (i.e. would be impacted if node_id failed), not including node_id
    itself.

    Time complexity: O(V + E).
    Space complexity: O(V).
    """

    if not graph.has_node(node_id):
        raise NodeNotFoundError(f"Node '{node_id}' does not exist.")

    visited: set[str] = {node_id}
    ancestors: set[str] = set()
    queue: deque[str] = deque([node_id])

    while queue:
        current = queue.popleft()

        for edge in graph.get_in_edges_for_node(current):
            if edge.source_id not in visited:
                visited.add(edge.source_id)
                ancestors.add(edge.source_id)
                queue.append(edge.source_id)

    return ancestors


@dataclass(frozen=True, slots=True)
class NodeRiskScore:
    """Criticality summary for a single node."""

    node_id: str
    blast_radius_size: int
    direct_dependents: int
    criticality_score: float


def compute_criticality_score(graph: Graph, node_id: str) -> NodeRiskScore:
    """
    Score a single node's criticality as its blast radius size
    normalized by the number of other nodes in the graph (0 = failing
    it impacts nothing else, 1 = failing it impacts every other node).

    Time complexity: O(V + E).
    """

    blast_radius = compute_blast_radius(graph, node_id)
    other_nodes = max(len(graph) - 1, 1)

    return NodeRiskScore(
        node_id=node_id,
        blast_radius_size=len(blast_radius),
        direct_dependents=len(graph.get_in_edges_for_node(node_id)),
        criticality_score=len(blast_radius) / other_nodes,
    )


def rank_nodes_by_risk(graph: Graph) -> list[NodeRiskScore]:
    """
    Score every node in the graph and return the scores sorted from
    most to least critical.

    Time complexity: O(V * (V + E)) -- a full backward BFS per node.
    Fine for enterprise-scale graphs (hundreds to low thousands of
    nodes); for very large graphs this could be optimized by
    condensing strongly connected components first.
    """

    scores = [compute_criticality_score(graph, node.id) for node in graph.nodes]
    scores.sort(key=lambda score: score.criticality_score, reverse=True)
    return scores


def find_single_points_of_failure(
    graph: Graph, threshold: float = 0.1
) -> list[NodeRiskScore]:
    """
    Return nodes whose criticality_score is at or above threshold
    (fraction of the graph impacted if they fail), sorted from most to
    least critical.

    Time complexity: O(V * (V + E)), dominated by rank_nodes_by_risk.
    """

    return [score for score in rank_nodes_by_risk(graph) if score.criticality_score >= threshold]
