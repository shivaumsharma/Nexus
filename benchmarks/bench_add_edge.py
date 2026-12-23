"""
bench_add_edge.py

Times building a graph with the current Graph.add_edge (duplicate check against
the source node's own outgoing edges, O(out-degree)) against a *reconstructed
baseline* that does what the code comment in Graph.add_edge describes as the
alternative: scan every edge already in the graph on each insertion (O(E) per
insertion, so O(E^2) to build a graph of E edges).

IMPORTANT, read before quoting a number from this file:
  * The baseline is a reconstruction written for this benchmark, not a copy of
    any historical version of the code. It isolates one thing: the duplicate
    check. Everything else (node creation, adjacency lists) is identical.
  * Both variants build the same generated graph (same seed), so the ratio is
    a like-for-like measurement of that one change, on this machine.
  * It is NOT a comparison against any third-party graph library.

Usage:
    python benchmarks/bench_add_edge.py                 # up to 5,000 nodes / 25,000 edges
    python benchmarks/bench_add_edge.py --full          # also 10,000 nodes / 50,000 edges
    python benchmarks/bench_add_edge.py --markdown out.md
"""

from __future__ import annotations

import argparse
import platform
import sys
import time
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
for _p in (_REPO_ROOT, _REPO_ROOT / "src"):  # src/ so it also runs without `pip install -e .`
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from benchmarks._common import format_markdown_table
from nexus.graph.edge import Edge
from nexus.graph.graph import Graph
from nexus.graph.node import Node
from nexus.graph.validators import validate_edge_endpoints_exist, validate_no_duplicate_edge
from nexus.utils.dataset_generator import generate_specs


class ScanAllEdgesGraph(Graph):
    """Reconstructed baseline: duplicate check scans every edge (O(E) per insertion)."""

    def add_edge(self, edge: Edge) -> None:
        validate_edge_endpoints_exist(edge, self._nodes)
        validate_no_duplicate_edge(edge, self._edges)  # <- the only difference
        self._edges.append(edge)
        self._adjacency[edge.source_id].append(edge)
        self._reverse_adjacency[edge.target_id].append(edge)


def _build(graph_cls: type[Graph], node_specs, edge_specs) -> int:
    g = graph_cls()
    for n in node_specs:
        g.add_node(Node(id=n.id, name=n.name, node_type=n.node_type))
    for e in edge_specs:
        g.add_edge(
            Edge(
                source_id=e.source_id,
                target_id=e.target_id,
                dependency_type=e.dependency_type,
                weight=e.weight,
            )
        )
    return len(g._edges)


def _time_build(graph_cls: type[Graph], node_specs, edge_specs) -> tuple[float, int]:
    start = time.perf_counter()
    count = _build(graph_cls, node_specs, edge_specs)
    return time.perf_counter() - start, count


def run(sizes: list[tuple[int, int]]) -> list[list[str]]:
    rows: list[list[str]] = []
    for nodes, edges in sizes:
        node_specs, edge_specs = generate_specs(nodes, edges, seed=0)
        # Best of 3 for the fast variant, one run for the slow one: it is deterministic
        # CPU work, and repeating it just burns minutes.
        fast, fast_count = min(_time_build(Graph, node_specs, edge_specs) for _ in range(3))
        slow, slow_count = _time_build(ScanAllEdgesGraph, node_specs, edge_specs)
        # Both variants must accept the same edges, otherwise the comparison is meaningless.
        assert fast_count == slow_count, (fast_count, slow_count)
        ratio = f"{slow / fast:,.0f}x"
        rows.append(
            [f"{nodes:,}", f"{len(edge_specs):,}", f"{slow:.3f}", f"{fast:.4f}", ratio]
        )
        print(
            f"{nodes:>7,} nodes / {len(edge_specs):>7,} edges: "
            f"scan-all {slow:9.3f}s   current {fast:8.4f}s   ratio {ratio:>9}",
            flush=True,
        )
    return rows


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--full",
        action="store_true",
        help="include 10,000 nodes / 50,000 edges (baseline takes a while)",
    )
    parser.add_argument("--markdown", help="write the result table to this file")
    args = parser.parse_args()

    sizes = [(500, 2_500), (1_000, 5_000), (2_500, 12_500), (5_000, 25_000)]
    if args.full:
        sizes.append((10_000, 50_000))

    rows = run(sizes)
    table = format_markdown_table(
        ["Nodes", "Edges", "Scan-all-edges baseline (s)", "Current add_edge (s)", "Ratio"], rows
    )
    header = (
        f"Python {platform.python_version()} on {platform.system()} {platform.machine()}, "
        "single run of the baseline, best of 3 for the current code.\n\n"
    )
    print("\n" + header + table)
    if args.markdown:
        Path(args.markdown).write_text(header + table + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
