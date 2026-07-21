"""
benchmark_traversal.py

Times BFS, DFS, cycle detection, topological sort, and weak/strong
connected components across a ladder of graph sizes. Each graph is
constructed once per size, outside the timed region.
"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from benchmarks._common import (
    BenchmarkSize,
    format_markdown_table,
    generate_benchmark_graph,
    size_ladder,
    time_call,
)
from nexus.algorithms import bfs, connected_components, cycle_detection, dfs
from nexus.algorithms.topological_sort import topological_sort as run_topological_sort
from nexus.graph.exceptions import GraphCycleError


def run(sizes: list[BenchmarkSize], repeats: int = 3) -> list[dict[str, object]]:
    results: list[dict[str, object]] = []

    for size in sizes:
        graph = generate_benchmark_graph(size, seed=1)
        start_id = graph.nodes[0].id

        row: dict[str, object] = {"nodes": size.nodes, "edges": len(graph.edges)}
        row["bfs_seconds"] = time_call(
            lambda g=graph, s=start_id: bfs.bfs_traversal(g, s), repeats=repeats
        )
        row["dfs_seconds"] = time_call(
            lambda g=graph, s=start_id: dfs.dfs_preorder(g, s), repeats=repeats
        )
        row["cycle_seconds"] = time_call(
            lambda g=graph: cycle_detection.find_cycle(g), repeats=repeats
        )
        row["weak_cc_seconds"] = time_call(
            lambda g=graph: connected_components.weakly_connected_components(g), repeats=repeats
        )
        row["strong_cc_seconds"] = time_call(
            lambda g=graph: connected_components.strongly_connected_components(g), repeats=repeats
        )

        # topological_sort requires a DAG; the shared graph above allows
        # occasional cycles (realistic for cycle-detection purposes), so
        # benchmark it against a separately generated guaranteed-acyclic
        # graph of the same size instead of skipping it.
        dag = generate_benchmark_graph(size, seed=1, acyclic_bias=1.0)
        try:
            row["topo_sort_seconds"] = time_call(
                lambda d=dag: run_topological_sort(d), repeats=repeats
            )
        except GraphCycleError:
            row["topo_sort_seconds"] = None

        results.append(row)

    return results


def format_results(results: list[dict[str, object]]) -> str:
    headers = [
        "Nodes",
        "Edges",
        "BFS (s)",
        "DFS (s)",
        "Cycle Check (s)",
        "Topo Sort (s)",
        "Weak CC (s)",
        "Strong CC (s)",
    ]
    rows = []
    for r in results:
        topo_seconds = r["topo_sort_seconds"]
        topo = f"{topo_seconds:.4f}" if topo_seconds is not None else "n/a (cyclic)"
        rows.append(
            [
                f"{r['nodes']:,}",
                f"{r['edges']:,}",
                f"{r['bfs_seconds']:.4f}",
                f"{r['dfs_seconds']:.4f}",
                f"{r['cycle_seconds']:.4f}",
                topo,
                f"{r['weak_cc_seconds']:.4f}",
                f"{r['strong_cc_seconds']:.4f}",
            ]
        )
    return format_markdown_table(headers, rows)


if __name__ == "__main__":
    ladder = size_ladder(max_nodes=10_000, max_edges=50_000)
    print(format_results(run(ladder)))
