"""
simulation_service.py

Loads the persisted graph and runs the cascading-failure simulation
over it.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from nexus.graph.edge import DependencyType
from nexus.repositories import graph_repository as repo
from nexus.simulation.cascading_failure import (
    CascadingFailureReport,
    CompoundFailureReport,
    simulate_cascading_failure,
    simulate_compound_failure,
)


async def run_cascading_failure(
    session: AsyncSession,
    failed_node_id: str,
    dependency_types: set[DependencyType] | None = None,
) -> CascadingFailureReport:
    graph = await repo.load_graph(session)
    return simulate_cascading_failure(graph, failed_node_id, dependency_types)


async def run_compound_failure(
    session: AsyncSession,
    failed_node_ids: list[str],
    dependency_types: set[DependencyType] | None = None,
) -> CompoundFailureReport:
    graph = await repo.load_graph(session)
    return simulate_compound_failure(graph, failed_node_ids, dependency_types)
