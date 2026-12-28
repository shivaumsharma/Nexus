"""
analysis_service.py

Loads the persisted graph and runs risk/criticality analysis over it. The
analysis runs in a thread so the event loop can keep serving other requests.
"""

from __future__ import annotations

import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

from nexus.analysis.risk_analysis import (
    NodeRiskScore,
    WeightedRiskScore,
    find_single_points_of_failure,
    rank_nodes_by_risk,
    rank_nodes_by_weighted_risk,
)
from nexus.repositories import graph_repository as repo

# Maps a node's metadata["risk_level"] (a real-world, dated, human-curated
# judgment -- see scripts/seed_bhel_demo.py) to a likelihood multiplier for
# weighted-risk scoring. Nodes without a recognized risk_level default to
# 1.0 (pure structural criticality) in rank_nodes_by_weighted_risk.
_RISK_LEVEL_LIKELIHOOD = {"high": 1.0, "moderate": 0.6, "low": 0.25}


async def run_risk_ranking(session: AsyncSession) -> list[NodeRiskScore]:
    graph = await repo.load_graph(session)
    return await asyncio.to_thread(rank_nodes_by_risk, graph)


async def run_spof_detection(session: AsyncSession, threshold: float = 0.1) -> list[NodeRiskScore]:
    graph = await repo.load_graph(session)
    return await asyncio.to_thread(find_single_points_of_failure, graph, threshold)


async def run_weighted_risk_ranking(session: AsyncSession) -> list[WeightedRiskScore]:
    graph = await repo.load_graph(session)
    likelihood_by_node = {
        node.id: _RISK_LEVEL_LIKELIHOOD[node.metadata["risk_level"]]
        for node in graph.nodes
        if node.metadata.get("risk_level") in _RISK_LEVEL_LIKELIHOOD
    }
    return await asyncio.to_thread(rank_nodes_by_weighted_risk, graph, likelihood_by_node)
