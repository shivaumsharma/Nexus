from nexus.algorithms.cycle_detection import find_cycle, has_cycle


def test_no_cycle_in_dag(make_graph) -> None:
    graph = make_graph(
        ["a", "b", "c", "d"],
        [("a", "b"), ("a", "c"), ("b", "d"), ("c", "d")],
    )

    assert has_cycle(graph) is False
    assert find_cycle(graph) is None


def test_detects_simple_cycle(make_graph) -> None:
    graph = make_graph(["a", "b", "c"], [("a", "b"), ("b", "c"), ("c", "a")])

    assert has_cycle(graph) is True

    cycle = find_cycle(graph)
    assert cycle is not None
    assert cycle[0] == cycle[-1]
    assert set(cycle) == {"a", "b", "c"}


def test_detects_cycle_in_larger_graph_with_disconnected_part(make_graph) -> None:
    graph = make_graph(
        ["a", "b", "c", "d", "e"],
        [("a", "b"), ("b", "c"), ("c", "b"), ("d", "e")],
    )

    cycle = find_cycle(graph)

    assert cycle is not None
    assert set(cycle) <= {"b", "c"}


def test_empty_graph_has_no_cycle(make_graph) -> None:
    graph = make_graph([], [])

    assert has_cycle(graph) is False


def test_single_node_no_cycle(make_graph) -> None:
    graph = make_graph(["a"], [])

    assert has_cycle(graph) is False
