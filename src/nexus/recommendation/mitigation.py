"""
mitigation.py

Turns risk analysis into actionable mitigation recommendations. For
every single point of failure, checks whether the graph already models
an alternate node of the same type its largest dependent could
diversify to, and quantifies the criticality drop that redirecting
would produce -- driven entirely by graph structure, not fabricated
data.
"""

from __future__ import annotations

from dataclasses import dataclass

from nexus.algorithms.max_flow import max_flow
from nexus.analysis.risk_analysis import compute_criticality_score, find_single_points_of_failure
from nexus.graph.edge import Edge
from nexus.graph.graph import Graph


@dataclass(frozen=True, slots=True)
class MitigationRecommendation:
    """A concrete suggestion for reducing a single point of failure's criticality."""

    node_id: str
    criticality_score: float
    direct_dependents: int
    bottleneck_capacity: float
    diversification_candidates: list[str]
    projected_criticality_score: float | None
    projected_reduction: float | None


def _clone_with_redirected_edge(graph: Graph, edge_to_redirect: Edge, new_target_id: str) -> Graph:
    """Rebuild graph via its public API, replacing one edge's target."""

    clone = Graph()
    for node in graph.nodes:
        clone.add_node(node)
    for edge in graph.edges:
        if edge is edge_to_redirect:
            clone.add_edge(
                Edge(
                    source_id=edge.source_id,
                    target_id=new_target_id,
                    dependency_type=edge.dependency_type,
                    weight=edge.weight,
                )
            )
        else:
            clone.add_edge(edge)
    return clone


def recommend_mitigations(graph: Graph, threshold: float = 0.1) -> list[MitigationRecommendation]:
    """
    For every single point of failure (criticality_score >= threshold),
    recommend redirecting its largest-weight dependent to another node
    of the same node_type already modeled elsewhere in the graph, and
    report the resulting criticality reduction.

    "Largest-weight dependent" is the highest-leverage edge to redirect
    -- the one contributing most to the node's blast radius. Candidates
    are nodes sharing node_type, other than the dependent itself, that
    it isn't already connected to; if none exist, projected_criticality_score and
    projected_reduction are both None.

    Time complexity: O(S * (V * (V + E) + V * E^2)) where S is the
    number of SPOFs -- one criticality recompute (O(V + E)) and one
    max_flow call (O(V * E^2)) per SPOF, both reusing existing
    primitives, on top of the O(V * (V + E)) SPOF detection itself.
    """

    recommendations: list[MitigationRecommendation] = []

    for score in find_single_points_of_failure(graph, threshold):
        node = graph.get_node(score.node_id)
        dependents = graph.get_in_edges_for_node(node.id)
        if not dependents:
            continue

        top_dependent = max(dependents, key=lambda edge: edge.weight)

        candidates = sorted(
            other.id
            for other in graph.nodes
            if other.node_type == node.node_type
            and other.id not in (node.id, top_dependent.source_id)
            and not graph.has_edge(top_dependent.source_id, other.id)
        )

        projected_score: float | None = None
        projected_reduction: float | None = None
        if candidates:
            clone = _clone_with_redirected_edge(graph, top_dependent, candidates[0])
            projected_score = compute_criticality_score(clone, node.id).criticality_score
            projected_reduction = score.criticality_score - projected_score

        recommendations.append(
            MitigationRecommendation(
                node_id=node.id,
                criticality_score=score.criticality_score,
                direct_dependents=len(dependents),
                bottleneck_capacity=max_flow(
                    graph, top_dependent.source_id, node.id
                ).max_flow,
                diversification_candidates=candidates,
                projected_criticality_score=projected_score,
                projected_reduction=projected_reduction,
            )
        )

    return recommendations
