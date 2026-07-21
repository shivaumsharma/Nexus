"""
benchmark_memory.py

Measures peak memory usage (via the stdlib tracemalloc module) for
constructing a graph and for running a BFS traversal over it, across a
ladder of graph sizes.
"""

from __future__ import annotations

import sys
import tracemalloc
from collections.abc import Callable
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from benchmarks._common import BenchmarkSize, format_markdown_table, size_ladder
from nexus.algorithms.bfs import bfs_traversal
from nexus.utils.dataset_generator import build_graph, generate_specs


def _peak_memory_bytes(fn: Callable[[], object]) -> int:
    tracemalloc.start()
    try:
        fn()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return peak


def run(sizes: list[BenchmarkSize]) -> list[dict[str, object]]:
    results: list[dict[str, object]] = []

    for size in sizes:
        node_specs, edge_specs = generate_specs(size.nodes, size.edges, seed=2)

        construction_peak = _peak_memory_bytes(
            lambda ns=node_specs, es=edge_specs: build_graph(ns, es)
        )

        graph = build_graph(node_specs, edge_specs)
        start_id = graph.nodes[0].id
        traversal_peak = _peak_memory_bytes(lambda g=graph, s=start_id: bfs_traversal(g, s))

        results.append(
            {
                "nodes": size.nodes,
                "edges": len(edge_specs),
                "construction_peak_mb": construction_peak / (1024 * 1024),
                "traversal_peak_mb": traversal_peak / (1024 * 1024),
                "bytes_per_node": construction_peak / size.nodes if size.nodes else 0,
            }
        )

    return results


def format_results(results: list[dict[str, object]]) -> str:
    headers = ["Nodes", "Edges", "Construction Peak (MB)", "BFS Peak (MB)", "Bytes/Node"]
    rows = [
        [
            f"{r['nodes']:,}",
            f"{r['edges']:,}",
            f"{r['construction_peak_mb']:.2f}",
            f"{r['traversal_peak_mb']:.4f}",
            f"{r['bytes_per_node']:.0f}",
        ]
        for r in results
    ]
    return format_markdown_table(headers, rows)


if __name__ == "__main__":
    ladder = size_ladder(max_nodes=10_000, max_edges=50_000)
    print(format_results(run(ladder)))
