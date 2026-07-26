import pytest

from nexus.graph.edge import DependencyType, Edge
from nexus.graph.graph import Graph
from nexus.graph.node import Node, NodeType
from nexus.simulation.cascading_failure import simulate_cascading_failure, simulate_compound_failure


def test_cascading_failure_propagates_to_all_dependents(make_graph) -> None:
    # a -> b -> c ; failing c should impact b (depth 1) then a (depth 2).
    graph = make_graph(["a", "b", "c"], [("a", "b"), ("b", "c")])

    report = simulate_cascading_failure(graph, "c")

    assert report.failed_node_id == "c"
    assert report.total_impacted == 2
    assert report.impacted_node_ids == ["b", "a"]
    assert report.impacted[0].depth == 1
    assert report.impacted[1].depth == 2


def test_cascading_failure_leaf_dependent_has_no_impact(make_graph) -> None:
    graph = make_graph(["a", "b", "c"], [("a", "b"), ("b", "c")])

    report = simulate_cascading_failure(graph, "a")

    assert report.total_impacted == 0
    assert report.impacted_node_ids == []


def test_cascading_failure_unknown_node_raises_error(make_graph) -> None:
    graph = make_graph(["a"], [])

    with pytest.raises(ValueError):
        simulate_cascading_failure(graph, "unknown")


def test_cascading_failure_filters_by_dependency_type() -> None:
    graph = Graph()
    for node_id in ("consumer", "hard-dep", "soft-dep"):
        graph.add_node(Node(id=node_id, name=node_id, node_type=NodeType.SERVICE))

    graph.add_edge(
        Edge(
            source_id="consumer",
            target_id="hard-dep",
            dependency_type=DependencyType.DEPENDS_ON,
        )
    )
    graph.add_edge(
        Edge(
            source_id="consumer",
            target_id="soft-dep",
            dependency_type=DependencyType.OWNED_BY,
        )
    )

    report = simulate_cascading_failure(
        graph, "hard-dep", dependency_types={DependencyType.DEPENDS_ON}
    )
    assert report.impacted_node_ids == ["consumer"]

    report = simulate_cascading_failure(
        graph, "soft-dep", dependency_types={DependencyType.DEPENDS_ON}
    )
    assert report.impacted_node_ids == []


def test_compound_failure_each_origin_impacts_its_own_branch(make_graph) -> None:
    # a1 -> b1 -> shared ; a2 -> b2 -> shared -- failing b1 and b2 together
    # should impact a1 and a2, each one hop from its own failed node.
    graph = make_graph(
        ["a1", "b1", "a2", "b2", "shared"],
        [("a1", "b1"), ("b1", "shared"), ("a2", "b2"), ("b2", "shared")],
    )

    report = simulate_compound_failure(graph, ["b1", "b2"])

    assert set(report.failed_node_ids) == {"b1", "b2"}
    assert report.total_impacted == 2
    assert set(report.impacted_node_ids) == {"a1", "a2"}
    assert all(impact.depth == 1 for impact in report.impacted)


def test_compound_failure_depth_is_from_nearest_failed_node(make_graph) -> None:
    # x -> y -> z ; failing y and z together, x is 1 hop from y, not 2 from z.
    graph = make_graph(["x", "y", "z"], [("x", "y"), ("y", "z")])

    report = simulate_compound_failure(graph, ["y", "z"])

    assert report.impacted_node_ids == ["x"]
    assert report.impacted[0].depth == 1


def test_compound_failure_dedupes_ids_preserving_order(make_graph) -> None:
    graph = make_graph(["a", "b"], [("a", "b")])

    report = simulate_compound_failure(graph, ["b", "b"])

    assert report.failed_node_ids == ["b"]
    assert report.impacted_node_ids == ["a"]


def test_compound_failure_unknown_node_raises_error(make_graph) -> None:
    graph = make_graph(["a"], [])

    with pytest.raises(ValueError):
        simulate_compound_failure(graph, ["a", "unknown"])
