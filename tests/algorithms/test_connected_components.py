from nexus.algorithms.connected_components import (
    strongly_connected_components,
    weakly_connected_components,
)


def _as_sets(components: list[list[str]]) -> set[frozenset[str]]:
    return {frozenset(component) for component in components}


def test_weakly_connected_components_groups_via_undirected_reachability(make_graph) -> None:
    graph = make_graph(
        ["a", "b", "c", "d", "e"],
        [("a", "b"), ("c", "b"), ("d", "e")],
    )

    components = weakly_connected_components(graph)

    assert _as_sets(components) == {frozenset({"a", "b", "c"}), frozenset({"d", "e"})}


def test_weakly_connected_components_isolated_node(make_graph) -> None:
    graph = make_graph(["a", "b"], [])

    components = weakly_connected_components(graph)

    assert _as_sets(components) == {frozenset({"a"}), frozenset({"b"})}


def test_weakly_connected_components_empty_graph(make_graph) -> None:
    graph = make_graph([], [])

    assert weakly_connected_components(graph) == []


def test_strongly_connected_components_simple_cycle(make_graph) -> None:
    graph = make_graph(["a", "b", "c"], [("a", "b"), ("b", "c"), ("c", "a")])

    components = strongly_connected_components(graph)

    assert _as_sets(components) == {frozenset({"a", "b", "c"})}


def test_strongly_connected_components_dag_has_singleton_components(make_graph) -> None:
    graph = make_graph(["a", "b", "c"], [("a", "b"), ("b", "c")])

    components = strongly_connected_components(graph)

    assert _as_sets(components) == {frozenset({"a"}), frozenset({"b"}), frozenset({"c"})}


def test_strongly_connected_components_mixed_graph(make_graph) -> None:
    # a <-> b form a cycle; c hangs off separately with no way back.
    graph = make_graph(
        ["a", "b", "c"],
        [("a", "b"), ("b", "a"), ("b", "c")],
    )

    components = strongly_connected_components(graph)

    assert _as_sets(components) == {frozenset({"a", "b"}), frozenset({"c"})}
