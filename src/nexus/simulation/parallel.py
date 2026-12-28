"""
parallel.py

Runs many independent failure scenarios over one graph, spread across
worker processes. The simulations are pure Python and CPU-bound, so threads
or asyncio alone would still take turns on the GIL.

Every scenario goes through simulate_compound_failure, so the answers are
the same as running them one by one.
"""

from __future__ import annotations

import asyncio
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from multiprocessing import get_context

from nexus.graph.edge import DependencyType
from nexus.graph.graph import Graph
from nexus.simulation.cascading_failure import simulate_compound_failure

# Small enough that a cancelled run stops quickly, large enough to keep messaging cheap.
_MAX_CHUNK = 500
# Below this many node and edge visits, starting processes costs more than it saves.
_MIN_PARALLEL_WORK = 5_000_000


@dataclass(frozen=True, slots=True)
class ScenarioResult:
    """How far one scenario spread. Kept small because it crosses process boundaries."""

    failed_node_ids: tuple[str, ...]
    total_impacted: int
    max_depth: int


def run_chunk(
    graph: Graph,
    scenarios: list[tuple[str, ...]],
    dependency_types: set[DependencyType] | None,
) -> list[ScenarioResult]:
    results = []
    for failed_node_ids in scenarios:
        report = simulate_compound_failure(graph, list(failed_node_ids), dependency_types)
        # Impacts are in breadth-first order, so the last one is the deepest.
        max_depth = report.impacted[-1].depth if report.impacted else 0
        results.append(ScenarioResult(failed_node_ids, report.total_impacted, max_depth))
    return results


_process_args: tuple[Graph, set[DependencyType] | None] | None = None


def _init_process(graph: Graph, dependency_types: set[DependencyType] | None) -> None:
    global _process_args
    _process_args = (graph, dependency_types)


def _run_chunk_in_process(scenarios: list[tuple[str, ...]]) -> list[ScenarioResult]:
    assert _process_args is not None
    graph, dependency_types = _process_args
    return run_chunk(graph, scenarios, dependency_types)


async def simulate_many(
    graph: Graph,
    scenarios: list[tuple[str, ...]],
    dependency_types: set[DependencyType] | None = None,
    workers: int = 1,
) -> list[ScenarioResult]:
    """
    Run every scenario and return the results in the same order. If one
    fails or the caller is cancelled, scenarios not yet started are dropped.
    """

    work = len(scenarios) * (len(graph) + len(graph.edges))
    if work < _MIN_PARALLEL_WORK:
        workers = 1

    size = max(1, min(_MAX_CHUNK, len(scenarios) // (workers * 4)))
    chunks = [scenarios[i : i + size] for i in range(0, len(scenarios), size)]

    if workers == 1:
        results = []
        for chunk in chunks:
            results += await asyncio.to_thread(run_chunk, graph, chunk, dependency_types)
        return results

    # "spawn": forking a process that already runs an event loop and threads can deadlock.
    pool = ProcessPoolExecutor(
        workers,
        mp_context=get_context("spawn"),
        initializer=_init_process,
        initargs=(graph, dependency_types),
    )
    try:
        futures = [asyncio.wrap_future(pool.submit(_run_chunk_in_process, c)) for c in chunks]
        parts = await asyncio.gather(*futures)
    finally:
        pool.shutdown(wait=False, cancel_futures=True)
    return [result for part in parts for result in part]
