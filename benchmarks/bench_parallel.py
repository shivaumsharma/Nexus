"""
bench_parallel.py

Times a failure sweep with one process and with several. Times include
starting the worker processes, and every run is checked to give the same
answers as the single-process run.

    python benchmarks/bench_parallel.py
    python benchmarks/bench_parallel.py --scenarios 100000 --workers 1 2 4
"""

from __future__ import annotations

import argparse
import asyncio
import os
import platform
import random
import sys
import time
from itertools import combinations
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO_ROOT))
sys.path.insert(0, str(_REPO_ROOT / "src"))

from benchmarks._common import format_markdown_table
from nexus.simulation.parallel import simulate_many
from nexus.utils.dataset_generator import generate_graph


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--nodes", type=int, default=750)
    parser.add_argument("--edges", type=int, default=3500)
    parser.add_argument("--scenarios", type=int, default=10_000, help="Random pairs of nodes.")
    parser.add_argument("--workers", type=int, nargs="+", default=[1, 2, 4, 8])
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()

    graph = generate_graph(args.nodes, args.edges, seed=42)
    pairs = list(combinations([node.id for node in graph.nodes], 2))
    scenarios = random.Random(42).sample(pairs, min(args.scenarios, len(pairs)))

    print(
        f"{len(graph)} nodes, {len(graph.edges)} edges, {len(scenarios)} pair failures, "
        f"best of {args.repeats}. Python {platform.python_version()}, {platform.system()}, "
        f"{os.cpu_count()} logical CPUs.\n"
    )

    rows: list[list[str]] = []
    baseline_seconds = 0.0
    baseline_results = None
    for workers in [1, *(w for w in args.workers if w != 1)]:
        times = []
        for _ in range(args.repeats):
            started = time.perf_counter()
            results = asyncio.run(simulate_many(graph, scenarios, workers=workers))
            times.append(time.perf_counter() - started)
        if baseline_results is None:
            baseline_results, baseline_seconds = results, min(times)
        elif results != baseline_results:
            raise SystemExit(f"{workers} workers gave different results")
        rows.append(
            [str(workers), f"{min(times):.2f}", f"{baseline_seconds / min(times):.1f}x"]
        )

    print(format_markdown_table(["Workers", "Seconds", "Speedup"], rows))


if __name__ == "__main__":
    main()
