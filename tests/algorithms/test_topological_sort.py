import pytest

from nexus.algorithms.topological_sort import topological_sort
from nexus.graph.exceptions import GraphCycleError


def test_topological_sort_respects_dependency_order(make_graph) -> None:
    graph = make_graph(
        ["a", "b", "c", "d"],
        [("a", "b"), ("a", "c"), ("b", "d"), ("c", "d")],
    )

    order = topological_sort(graph)

    assert set(order) == {"a", "b", "c", "d"}
    assert order.index("a") < order.index("b")
    assert order.index("a") < order.index("c")
    assert order.index("b") < order.index("d")
    assert order.index("c") < order.index("d")


def test_topological_sort_empty_graph(make_graph) -> None:
    graph = make_graph([], [])

    assert topological_sort(graph) == []


def test_topological_sort_disconnected_nodes(make_graph) -> None:
    graph = make_graph(["a", "b", "c"], [("a", "b")])

    order = topological_sort(graph)

    assert set(order) == {"a", "b", "c"}
    assert order.index("a") < order.index("b")


def test_topological_sort_raises_on_cycle(make_graph) -> None:
    graph = make_graph(["a", "b", "c"], [("a", "b"), ("b", "c"), ("c", "a")])

    with pytest.raises(GraphCycleError):
        topological_sort(graph)


def test_graph_cycle_error_is_a_value_error(make_graph) -> None:
    graph = make_graph(["a", "b"], [("a", "b"), ("b", "a")])

    with pytest.raises(ValueError):
        topological_sort(graph)
