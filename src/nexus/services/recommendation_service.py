"""
recommendation_service.py

Loads the persisted graph and runs the mitigation-recommendation engine
over it.
"""

from __future__ import annotations

import asyncio

from sqlalchemy.ext.asyncio import AsyncSession

from nexus.recommendation.mitigation import MitigationRecommendation, recommend_mitigations
from nexus.repositories import graph_repository as repo


async def run_mitigation_recommendations(
    session: AsyncSession, threshold: float = 0.1
) -> list[MitigationRecommendation]:
    graph = await repo.load_graph(session)
    return await asyncio.to_thread(recommend_mitigations, graph, threshold)
