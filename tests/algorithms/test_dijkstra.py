import pytest

from nexus.algorithms.dijkstra import dijkstra_shortest_path
from nexus.graph.edge import DependencyType, Edge
from nexus.graph.graph import Graph
from nexus.graph.node import Node, NodeType


def _weighted_graph() -> Graph:
    # a -> b -> d costs 1+1=2 ; a -> d direct costs 10 -- fewer hops, higher cost.
    graph = Graph()
    for node_id in ("a", "b", "d"):
        graph.add_node(Node(id=node_id, name=node_id, node_type=NodeType.SERVICE))
    graph.add_edge(Edge("a", "b", DependencyType.DEPENDS_ON, weight=1.0))
    graph.add_edge(Edge("b", "d", DependencyType.DEPENDS_ON, weight=1.0))
    graph.add_edge(Edge("a", "d", DependencyType.USES, weight=10.0))
    return graph


def test_dijkstra_prefers_lower_cost_over_fewer_hops() -> None:
    graph = _weighted_graph()

    result = dijkstra_shortest_path(graph, "a", "d")

    assert result is not None
    assert result.node_ids == ["a", "b", "d"]
    assert result.total_cost == pytest.approx(2.0)


def test_dijkstra_same_start_and_target(make_graph) -> None:
    graph = make_graph(["a"], [])

    result = dijkstra_shortest_path(graph, "a", "a")

    assert result is not None
    assert result.node_ids == ["a"]
    assert result.total_cost == pytest.approx(0.0)


def test_dijkstra_returns_none_when_unreachable(make_graph) -> None:
    graph = make_graph(["a", "b"], [])

    assert dijkstra_shortest_path(graph, "a", "b") is None


def test_dijkstra_unknown_start_raises_error(make_graph) -> None:
    graph = make_graph(["a"], [])

    with pytest.raises(ValueError):
        dijkstra_shortest_path(graph, "unknown", "a")


def test_dijkstra_unknown_target_raises_error(make_graph) -> None:
    graph = make_graph(["a"], [])

    with pytest.raises(ValueError):
        dijkstra_shortest_path(graph, "a", "unknown")
