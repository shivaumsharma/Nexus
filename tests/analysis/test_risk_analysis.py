import pytest

from nexus.analysis.risk_analysis import (
    compute_blast_radius,
    compute_criticality_score,
    find_single_points_of_failure,
    rank_nodes_by_risk,
)


def test_blast_radius_of_chain(make_graph) -> None:
    # a --depends_on--> b --depends_on--> c
    graph = make_graph(["a", "b", "c"], [("a", "b"), ("b", "c")])

    assert compute_blast_radius(graph, "c") == {"a", "b"}
    assert compute_blast_radius(graph, "b") == {"a"}
    assert compute_blast_radius(graph, "a") == set()


def test_blast_radius_unknown_node_raises_error(make_graph) -> None:
    graph = make_graph(["a"], [])

    with pytest.raises(ValueError):
        compute_blast_radius(graph, "unknown")


def test_blast_radius_with_fan_in(make_graph) -> None:
    # both a and b depend directly on shared -> shared is critical.
    graph = make_graph(["a", "b", "shared"], [("a", "shared"), ("b", "shared")])

    assert compute_blast_radius(graph, "shared") == {"a", "b"}


def test_criticality_score_normalizes_by_graph_size(make_graph) -> None:
    graph = make_graph(["a", "b", "c"], [("a", "b"), ("b", "c")])

    score = compute_criticality_score(graph, "c")

    assert score.node_id == "c"
    assert score.blast_radius_size == 2
    assert score.direct_dependents == 1
    assert score.criticality_score == pytest.approx(1.0)


def test_criticality_score_for_leaf_dependent_is_zero(make_graph) -> None:
    graph = make_graph(["a", "b", "c"], [("a", "b"), ("b", "c")])

    score = compute_criticality_score(graph, "a")

    assert score.blast_radius_size == 0
    assert score.criticality_score == pytest.approx(0.0)


def test_rank_nodes_by_risk_orders_descending(make_graph) -> None:
    graph = make_graph(["a", "b", "c"], [("a", "b"), ("b", "c")])

    ranked = rank_nodes_by_risk(graph)

    assert [score.node_id for score in ranked] == ["c", "b", "a"]


def test_find_single_points_of_failure_respects_threshold(make_graph) -> None:
    graph = make_graph(["a", "b", "c"], [("a", "b"), ("b", "c")])

    spofs = find_single_points_of_failure(graph, threshold=0.6)

    assert [score.node_id for score in spofs] == ["c"]


def test_find_single_points_of_failure_empty_when_threshold_too_high(make_graph) -> None:
    graph = make_graph(["a", "b", "c"], [("a", "b"), ("b", "c")])

    assert find_single_points_of_failure(graph, threshold=1.1) == []
