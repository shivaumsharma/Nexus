from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.api.caching import cached_response
from nexus.api.deps import require_role
from nexus.api.schemas.recommendation import (
    MitigationRecommendationResponse,
    MitigationRecommendationsResponse,
)
from nexus.core.rbac import Role
from nexus.db.session import get_db
from nexus.services import recommendation_service

router = APIRouter(prefix="/recommendation", tags=["recommendation"])


@router.get(
    "/mitigations",
    response_model=MitigationRecommendationsResponse,
    dependencies=[Depends(require_role(Role.VIEWER))],
)
async def mitigations(
    request: Request,
    threshold: float = Query(0.1, ge=0.0, le=1.0),
    session: AsyncSession = Depends(get_db),
) -> Response:
    async def compute() -> MitigationRecommendationsResponse:
        recs = await recommendation_service.run_mitigation_recommendations(session, threshold)
        return MitigationRecommendationsResponse(
            recommendations=[MitigationRecommendationResponse.from_domain(r) for r in recs]
        )

    return await cached_response(request, session, "mitigations", {"threshold": threshold}, compute)
