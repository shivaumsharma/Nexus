"""
tasks.py

The work done by the background worker.
"""

from __future__ import annotations

import logging
import time
from itertools import combinations
from typing import Any

from nexus.core.config import get_settings
from nexus.graph.edge import DependencyType
from nexus.repositories import graph_repository as repo
from nexus.simulation.parallel import simulate_many

logger = logging.getLogger(__name__)


async def failure_sweep(
    ctx: dict[str, Any],
    node_ids: list[str] | None,
    failures_at_once: int,
    dependency_types: list[str] | None,
    top: int,
) -> dict[str, Any]:
    """
    Fail every node (or every pair) in turn and return the scenarios that
    take down the most. node_ids of None means the whole graph.
    """

    started = time.perf_counter()
    async with ctx["sessionmaker"]() as session:
        graph = await repo.load_graph(session)

    candidates = [node.id for node in graph.nodes] if node_ids is None else node_ids
    scenarios = list(combinations(candidates, failures_at_once))
    types = {DependencyType(t) for t in dependency_types} if dependency_types else None

    results = await simulate_many(graph, scenarios, types, get_settings().simulation_workers)
    results.sort(key=lambda r: r.total_impacted, reverse=True)

    logger.info(
        "sweep finished",
        extra={
            "job_id": ctx["job_id"],
            "scenarios": len(scenarios),
            "duration_ms": round((time.perf_counter() - started) * 1000),
        },
    )
    return {
        "scenarios_run": len(scenarios),
        "worst": [
            {
                "failed_node_ids": list(r.failed_node_ids),
                "total_impacted": r.total_impacted,
                "max_depth": r.max_depth,
            }
            for r in results[:top]
        ],
    }
