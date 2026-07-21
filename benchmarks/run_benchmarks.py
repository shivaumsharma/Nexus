"""
run_benchmarks.py

CLI entrypoint: runs the construction, traversal, and memory
benchmarks across a size ladder up to --max-nodes / --max-edges (or a
small fixed ladder with --quick, for a fast sanity check) and writes a
combined Markdown report.

    python benchmarks/run_benchmarks.py --max-nodes 10000 --max-edges 50000
    python benchmarks/run_benchmarks.py --quick
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, datetime
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from benchmarks import benchmark_construction, benchmark_memory, benchmark_traversal
from benchmarks._common import BenchmarkSize, size_ladder


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the Nexus benchmarking suite.")
    parser.add_argument("--max-nodes", type=int, default=10_000)
    parser.add_argument("--max-edges", type=int, default=50_000)
    parser.add_argument("--repeats", type=int, default=3)
    parser.add_argument(
        "--quick", action="store_true", help="Use a single small size for a fast sanity check."
    )
    parser.add_argument("--output", type=Path, default=_REPO_ROOT / "benchmarks" / "results.md")
    return parser.parse_args()


def main() -> None:
    args = _parse_args()

    sizes = (
        [BenchmarkSize(nodes=200, edges=800)]
        if args.quick
        else size_ladder(args.max_nodes, args.max_edges)
    )

    construction_results = benchmark_construction.run(sizes, repeats=args.repeats)
    traversal_results = benchmark_traversal.run(sizes, repeats=args.repeats)
    memory_results = benchmark_memory.run(sizes)

    report = "\n\n".join(
        [
            "# Nexus Benchmark Results",
            f"Generated: {datetime.now(UTC).isoformat()}",
            "## Construction",
            benchmark_construction.format_results(construction_results),
            "## Traversal",
            benchmark_traversal.format_results(traversal_results),
            "## Memory",
            benchmark_memory.format_results(memory_results),
        ]
    )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(report + "\n")

    print(report)
    print(f"\nWritten to {args.output}")


if __name__ == "__main__":
    main()
