from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.api.deps import require_role
from nexus.api.schemas.analysis import (
    NodeRiskScoreResponse,
    RiskAnalysisResponse,
    WeightedRiskAnalysisResponse,
    WeightedRiskScoreResponse,
)
from nexus.core.rbac import Role
from nexus.db.session import get_db
from nexus.services import analysis_service

router = APIRouter(prefix="/analysis", tags=["analysis"])


@router.get(
    "/risk", response_model=RiskAnalysisResponse, dependencies=[Depends(require_role(Role.VIEWER))]
)
async def risk(session: AsyncSession = Depends(get_db)) -> RiskAnalysisResponse:
    scores = await analysis_service.run_risk_ranking(session)
    return RiskAnalysisResponse(scores=[NodeRiskScoreResponse.from_domain(s) for s in scores])


@router.get(
    "/spof", response_model=RiskAnalysisResponse, dependencies=[Depends(require_role(Role.VIEWER))]
)
async def spof(
    threshold: float = Query(0.1, ge=0.0, le=1.0), session: AsyncSession = Depends(get_db)
) -> RiskAnalysisResponse:
    scores = await analysis_service.run_spof_detection(session, threshold)
    return RiskAnalysisResponse(scores=[NodeRiskScoreResponse.from_domain(s) for s in scores])


@router.get(
    "/risk/weighted",
    response_model=WeightedRiskAnalysisResponse,
    dependencies=[Depends(require_role(Role.VIEWER))],
)
async def weighted_risk(session: AsyncSession = Depends(get_db)) -> WeightedRiskAnalysisResponse:
    scores = await analysis_service.run_weighted_risk_ranking(session)
    return WeightedRiskAnalysisResponse(
        scores=[WeightedRiskScoreResponse.from_domain(s) for s in scores]
    )
