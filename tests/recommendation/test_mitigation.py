import pytest

from nexus.graph.edge import DependencyType, Edge
from nexus.graph.graph import Graph
from nexus.graph.node import Node, NodeType
from nexus.recommendation.mitigation import recommend_mitigations


def _graph_with_single_sourced_supplier() -> Graph:
    graph = Graph()
    graph.add_node(Node(id="app", name="App", node_type=NodeType.APPLICATION))
    graph.add_node(Node(id="supplier-a", name="Supplier A", node_type=NodeType.SUPPLIER))
    graph.add_node(Node(id="supplier-b", name="Supplier B", node_type=NodeType.SUPPLIER))
    graph.add_edge(Edge("app", "supplier-a", DependencyType.DEPENDS_ON, weight=2.0))
    return graph


def test_recommend_mitigations_finds_diversification_candidate() -> None:
    graph = _graph_with_single_sourced_supplier()

    recs = recommend_mitigations(graph, threshold=0.1)

    assert len(recs) == 1
    rec = recs[0]
    assert rec.node_id == "supplier-a"
    assert rec.criticality_score == pytest.approx(0.5)
    assert rec.direct_dependents == 1
    assert rec.bottleneck_capacity == pytest.approx(2.0)
    assert rec.diversification_candidates == ["supplier-b"]
    assert rec.projected_criticality_score == pytest.approx(0.0)
    assert rec.projected_reduction == pytest.approx(0.5)


def test_recommend_mitigations_no_candidates_when_only_node_of_its_type() -> None:
    graph = Graph()
    graph.add_node(Node(id="app", name="App", node_type=NodeType.APPLICATION))
    graph.add_node(Node(id="supplier-a", name="Supplier A", node_type=NodeType.SUPPLIER))
    graph.add_edge(Edge("app", "supplier-a", DependencyType.DEPENDS_ON, weight=1.0))

    recs = recommend_mitigations(graph, threshold=0.1)

    assert len(recs) == 1
    assert recs[0].diversification_candidates == []
    assert recs[0].projected_criticality_score is None
    assert recs[0].projected_reduction is None


def test_recommend_mitigations_respects_threshold() -> None:
    graph = _graph_with_single_sourced_supplier()

    recs = recommend_mitigations(graph, threshold=0.9)

    assert recs == []


def test_recommend_mitigations_does_not_mutate_original_graph() -> None:
    graph = _graph_with_single_sourced_supplier()

    recommend_mitigations(graph, threshold=0.1)

    assert graph.has_edge("app", "supplier-a")
    assert not graph.has_edge("app", "supplier-b")


def test_recommend_mitigations_excludes_candidate_already_connected() -> None:
    # app already depends on both suppliers -- redirecting to supplier-b
    # wouldn't diversify anything, so it shouldn't be recommended.
    graph = _graph_with_single_sourced_supplier()
    graph.add_edge(Edge("app", "supplier-b", DependencyType.DEPENDS_ON, weight=1.0))

    recs = recommend_mitigations(graph, threshold=0.1)

    by_id = {rec.node_id: rec for rec in recs}
    assert by_id["supplier-a"].diversification_candidates == []


@pytest.mark.parametrize("dependent", ["a-service", "z-service"])
def test_recommend_mitigations_never_suggests_the_dependent_itself(dependent: str) -> None:
    graph = Graph()
    for node_id in (dependent, "m-service", "n-service"):
        graph.add_node(Node(id=node_id, name=node_id, node_type=NodeType.SERVICE))
    graph.add_edge(Edge(dependent, "m-service", DependencyType.USES))

    [rec] = recommend_mitigations(graph, threshold=0.1)

    assert rec.node_id == "m-service"
    assert rec.diversification_candidates == ["n-service"]
    assert rec.projected_criticality_score == pytest.approx(0.0)


def test_recommend_mitigations_no_candidates_when_only_the_dependent_shares_its_type() -> None:
    graph = Graph()
    for node_id in ("a", "b"):
        graph.add_node(Node(id=node_id, name=node_id, node_type=NodeType.SERVICE))
    graph.add_edge(Edge("a", "b", DependencyType.USES))

    [rec] = recommend_mitigations(graph, threshold=0.1)

    assert rec.diversification_candidates == []
    assert rec.projected_reduction is None
