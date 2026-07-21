import pytest

from nexus.algorithms.bfs import bfs_traversal, shortest_path


def test_bfs_traversal_visits_all_reachable_nodes(make_graph) -> None:
    graph = make_graph(
        ["a", "b", "c", "d", "e"],
        [("a", "b"), ("a", "c"), ("b", "d"), ("c", "d"), ("d", "e")],
    )

    order = bfs_traversal(graph, "a")

    assert order[0] == "a"
    assert set(order) == {"a", "b", "c", "d", "e"}
    assert order.index("b") < order.index("d")
    assert order.index("c") < order.index("d")
    assert order.index("d") < order.index("e")


def test_bfs_traversal_ignores_unreachable_nodes(make_graph) -> None:
    graph = make_graph(["a", "b", "c"], [("a", "b")])

    order = bfs_traversal(graph, "a")

    assert order == ["a", "b"]


def test_bfs_traversal_single_node(make_graph) -> None:
    graph = make_graph(["a"], [])

    assert bfs_traversal(graph, "a") == ["a"]


def test_bfs_traversal_unknown_start_raises_error(make_graph) -> None:
    graph = make_graph(["a"], [])

    with pytest.raises(ValueError):
        bfs_traversal(graph, "unknown")


def test_shortest_path_finds_shortest_route(make_graph) -> None:
    graph = make_graph(
        ["a", "b", "c", "d"],
        [("a", "b"), ("b", "d"), ("a", "c"), ("c", "d")],
    )

    path = shortest_path(graph, "a", "d")

    assert path is not None
    assert len(path) == 3
    assert path[0] == "a"
    assert path[-1] == "d"


def test_shortest_path_same_start_and_target(make_graph) -> None:
    graph = make_graph(["a"], [])

    assert shortest_path(graph, "a", "a") == ["a"]


def test_shortest_path_returns_none_when_unreachable(make_graph) -> None:
    graph = make_graph(["a", "b"], [])

    assert shortest_path(graph, "a", "b") is None


def test_shortest_path_unknown_node_raises_error(make_graph) -> None:
    graph = make_graph(["a"], [])

    with pytest.raises(ValueError):
        shortest_path(graph, "a", "unknown")
