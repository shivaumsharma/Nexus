"""
_common.py

Shared helpers for the benchmarking suite: graph size ladder, timing,
and Markdown table formatting. Stdlib only (time, dataclasses) --
deliberately no external benchmarking library, matching the rest of
the graph engine.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass

from nexus.graph.graph import Graph
from nexus.utils.dataset_generator import build_graph, generate_specs


@dataclass(frozen=True, slots=True)
class BenchmarkSize:
    nodes: int
    edges: int

    def __str__(self) -> str:
        return f"{self.nodes:,} nodes / {self.edges:,} edges"


def size_ladder(max_nodes: int, max_edges: int) -> list[BenchmarkSize]:
    """A handful of sizes stepping up to (max_nodes, max_edges)."""

    fractions = (0.01, 0.1, 0.5, 1.0)
    sizes: list[BenchmarkSize] = []
    seen_node_counts: set[int] = set()

    for fraction in fractions:
        nodes = max(10, int(max_nodes * fraction))
        edges = max(20, int(max_edges * fraction))
        if nodes in seen_node_counts:
            continue
        seen_node_counts.add(nodes)
        sizes.append(BenchmarkSize(nodes=nodes, edges=edges))

    return sizes


def generate_benchmark_graph(
    size: BenchmarkSize, seed: int = 0, acyclic_bias: float = 0.8
) -> Graph:
    node_specs, edge_specs = generate_specs(
        size.nodes, size.edges, seed=seed, acyclic_bias=acyclic_bias
    )
    return build_graph(node_specs, edge_specs)


def time_call(fn: Callable[[], object], repeats: int = 3) -> float:
    """Run fn() repeats times and return the best (minimum) wall-clock time in seconds."""

    best = float("inf")
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        best = min(best, time.perf_counter() - start)
    return best


def format_markdown_table(headers: list[str], rows: list[list[str]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "| " + " | ".join(["---"] * len(headers)) + " |"]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return "\n".join(lines)
