"""
analysis_service.py

Loads the persisted graph and runs risk/criticality analysis over it.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from nexus.analysis.risk_analysis import (
    NodeRiskScore,
    find_single_points_of_failure,
    rank_nodes_by_risk,
)
from nexus.repositories import graph_repository as repo


async def run_risk_ranking(session: AsyncSession) -> list[NodeRiskScore]:
    graph = await repo.load_graph(session)
    return rank_nodes_by_risk(graph)


async def run_spof_detection(session: AsyncSession, threshold: float = 0.1) -> list[NodeRiskScore]:
    graph = await repo.load_graph(session)
    return find_single_points_of_failure(graph, threshold)
