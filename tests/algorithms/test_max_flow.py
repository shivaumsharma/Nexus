import pytest

from nexus.algorithms.max_flow import max_flow
from nexus.graph.edge import DependencyType, Edge
from nexus.graph.graph import Graph
from nexus.graph.node import Node, NodeType


def _graph(node_ids: tuple[str, ...]) -> Graph:
    graph = Graph()
    for node_id in node_ids:
        graph.add_node(Node(id=node_id, name=node_id, node_type=NodeType.SERVICE))
    return graph


def test_max_flow_sums_disjoint_parallel_paths() -> None:
    # s -> m1 -> t and s -> m2 -> t, each leg capacity 1 -- two independent routes.
    graph = _graph(("s", "m1", "m2", "t"))
    graph.add_edge(Edge("s", "m1", DependencyType.DEPENDS_ON, weight=1.0))
    graph.add_edge(Edge("m1", "t", DependencyType.DEPENDS_ON, weight=1.0))
    graph.add_edge(Edge("s", "m2", DependencyType.DEPENDS_ON, weight=1.0))
    graph.add_edge(Edge("m2", "t", DependencyType.DEPENDS_ON, weight=1.0))

    result = max_flow(graph, "s", "t")

    assert result.max_flow == pytest.approx(2.0)
    cut_pairs = {(edge.source_id, edge.target_id) for edge in result.min_cut_edges}
    assert cut_pairs == {("s", "m1"), ("s", "m2")}


def test_max_flow_bottleneck_is_the_smaller_capacity() -> None:
    # s -(5)-> a -(3)-> t: the a->t leg is the bottleneck and the min cut.
    graph = _graph(("s", "a", "t"))
    graph.add_edge(Edge("s", "a", DependencyType.DEPENDS_ON, weight=5.0))
    graph.add_edge(Edge("a", "t", DependencyType.DEPENDS_ON, weight=3.0))

    result = max_flow(graph, "s", "t")

    assert result.max_flow == pytest.approx(3.0)
    assert [(e.source_id, e.target_id) for e in result.min_cut_edges] == [("a", "t")]


def test_max_flow_sums_parallel_edge_types_between_same_pair() -> None:
    graph = _graph(("s", "t"))
    graph.add_edge(Edge("s", "t", DependencyType.DEPENDS_ON, weight=2.0))
    graph.add_edge(Edge("s", "t", DependencyType.USES, weight=3.0))

    result = max_flow(graph, "s", "t")

    assert result.max_flow == pytest.approx(5.0)


def test_max_flow_zero_when_no_path_exists() -> None:
    graph = _graph(("s", "t"))

    result = max_flow(graph, "s", "t")

    assert result.max_flow == pytest.approx(0.0)
    assert result.min_cut_edges == []


def test_max_flow_unknown_node_raises_error(make_graph) -> None:
    graph = make_graph(["a"], [])

    with pytest.raises(ValueError):
        max_flow(graph, "a", "unknown")


def test_max_flow_rejects_same_source_and_sink(make_graph) -> None:
    graph = make_graph(["a"], [])

    with pytest.raises(ValueError):
        max_flow(graph, "a", "a")
