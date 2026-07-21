import json

from nexus.utils.dataset_generator import (
    build_graph,
    export_to_json,
    generate_graph,
    generate_specs,
)


def test_generate_specs_produces_requested_node_count() -> None:
    node_specs, edge_specs = generate_specs(node_count=100, edge_count=300, seed=1)

    assert len(node_specs) == 100
    assert len(edge_specs) <= 300
    assert len({spec.id for spec in node_specs}) == 100


def test_generate_specs_has_no_self_loops_or_duplicate_edges() -> None:
    _, edge_specs = generate_specs(node_count=200, edge_count=800, seed=2)

    seen = set()
    for spec in edge_specs:
        assert spec.source_id != spec.target_id
        key = (spec.source_id, spec.target_id, spec.dependency_type)
        assert key not in seen
        seen.add(key)


def test_generate_specs_is_deterministic_given_a_seed() -> None:
    first = generate_specs(node_count=50, edge_count=150, seed=42)
    second = generate_specs(node_count=50, edge_count=150, seed=42)

    assert first == second


def test_build_graph_produces_a_valid_graph() -> None:
    node_specs, edge_specs = generate_specs(node_count=50, edge_count=150, seed=3)

    graph = build_graph(node_specs, edge_specs)

    assert len(graph) == 50
    assert len(graph.edges) == len(edge_specs)


def test_generate_graph_end_to_end() -> None:
    graph = generate_graph(node_count=500, edge_count=2000, seed=7)

    assert len(graph) == 500
    assert 0 < len(graph.edges) <= 2000


def test_export_to_json_round_trips(tmp_path) -> None:
    node_specs, edge_specs = generate_specs(node_count=20, edge_count=50, seed=9)
    output_path = tmp_path / "graph.json"

    export_to_json(node_specs, edge_specs, output_path)

    payload = json.loads(output_path.read_text())
    assert len(payload["nodes"]) == 20
    assert len(payload["edges"]) == len(edge_specs)
    assert payload["nodes"][0]["id"] == node_specs[0].id
