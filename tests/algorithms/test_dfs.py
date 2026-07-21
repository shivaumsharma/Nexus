import pytest

from nexus.algorithms.dfs import dfs_postorder, dfs_preorder


def test_dfs_preorder_visits_all_reachable_nodes(make_graph) -> None:
    graph = make_graph(
        ["a", "b", "c", "d"],
        [("a", "b"), ("a", "c"), ("b", "d")],
    )

    order = dfs_preorder(graph, "a")

    assert order[0] == "a"
    assert set(order) == {"a", "b", "c", "d"}
    # b is discovered (and its subtree explored) before c, so d appears
    # before c in preorder.
    assert order.index("b") < order.index("d")
    assert order.index("d") < order.index("c")


def test_dfs_preorder_single_node(make_graph) -> None:
    graph = make_graph(["a"], [])

    assert dfs_preorder(graph, "a") == ["a"]


def test_dfs_preorder_unknown_start_raises_error(make_graph) -> None:
    graph = make_graph(["a"], [])

    with pytest.raises(ValueError):
        dfs_preorder(graph, "unknown")


def test_dfs_postorder_emits_children_before_parent(make_graph) -> None:
    graph = make_graph(
        ["a", "b", "c"],
        [("a", "b"), ("b", "c")],
    )

    order = dfs_postorder(graph, "a")

    assert order == ["c", "b", "a"]


def test_dfs_postorder_handles_diamond(make_graph) -> None:
    graph = make_graph(
        ["a", "b", "c", "d"],
        [("a", "b"), ("a", "c"), ("b", "d"), ("c", "d")],
    )

    order = dfs_postorder(graph, "a")

    assert set(order) == {"a", "b", "c", "d"}
    assert order[-1] == "a"
    assert order.index("d") < order.index("b")


def test_dfs_postorder_unknown_start_raises_error(make_graph) -> None:
    graph = make_graph(["a"], [])

    with pytest.raises(ValueError):
        dfs_postorder(graph, "unknown")
