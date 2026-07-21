"""
benchmark_construction.py

Times Graph construction (Node/Edge insertion via Graph.add_node /
Graph.add_edge) across a ladder of graph sizes, up to 10,000 nodes /
50,000 edges by default. Spec generation (dataset_generator.generate_specs)
happens outside the timed region -- only the construction itself is timed.
"""

from __future__ import annotations

import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from benchmarks._common import BenchmarkSize, format_markdown_table, size_ladder, time_call
from nexus.utils.dataset_generator import build_graph, generate_specs


def run(sizes: list[BenchmarkSize], repeats: int = 3) -> list[dict[str, object]]:
    results: list[dict[str, object]] = []

    for size in sizes:
        node_specs, edge_specs = generate_specs(size.nodes, size.edges, seed=0)

        elapsed = time_call(
            lambda ns=node_specs, es=edge_specs: build_graph(ns, es), repeats=repeats
        )
        total_elements = size.nodes + len(edge_specs)

        results.append(
            {
                "nodes": size.nodes,
                "edges": len(edge_specs),
                "seconds": elapsed,
                "elements_per_second": total_elements / elapsed if elapsed > 0 else float("inf"),
            }
        )

    return results


def format_results(results: list[dict[str, object]]) -> str:
    rows = [
        [
            f"{r['nodes']:,}",
            f"{r['edges']:,}",
            f"{r['seconds']:.4f}",
            f"{r['elements_per_second']:,.0f}",
        ]
        for r in results
    ]
    return format_markdown_table(["Nodes", "Edges", "Time (s)", "Elements/sec"], rows)


if __name__ == "__main__":
    ladder = size_ladder(max_nodes=10_000, max_edges=50_000)
    print(format_results(run(ladder)))
