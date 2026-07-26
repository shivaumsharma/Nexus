from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.api.deps import require_role
from nexus.api.schemas.simulation import (
    CascadingFailureRequest,
    CascadingFailureResponse,
    CompoundFailureRequest,
    CompoundFailureResponse,
    FailureImpactResponse,
)
from nexus.core.rbac import Role
from nexus.db.session import get_db
from nexus.services import simulation_service

router = APIRouter(prefix="/simulation", tags=["simulation"])


@router.post(
    "/cascading-failure",
    response_model=CascadingFailureResponse,
    dependencies=[Depends(require_role(Role.VIEWER))],
)
async def cascading_failure(
    payload: CascadingFailureRequest, session: AsyncSession = Depends(get_db)
) -> CascadingFailureResponse:
    dependency_types = set(payload.dependency_types) if payload.dependency_types else None
    report = await simulation_service.run_cascading_failure(
        session, payload.failed_node_id, dependency_types
    )
    return CascadingFailureResponse(
        failed_node_id=report.failed_node_id,
        total_impacted=report.total_impacted,
        impacted=[
            FailureImpactResponse(node_id=impact.node_id, depth=impact.depth)
            for impact in report.impacted
        ],
    )


@router.post(
    "/compound-failure",
    response_model=CompoundFailureResponse,
    dependencies=[Depends(require_role(Role.VIEWER))],
)
async def compound_failure(
    payload: CompoundFailureRequest, session: AsyncSession = Depends(get_db)
) -> CompoundFailureResponse:
    dependency_types = set(payload.dependency_types) if payload.dependency_types else None
    report = await simulation_service.run_compound_failure(
        session, payload.failed_node_ids, dependency_types
    )
    return CompoundFailureResponse(
        failed_node_ids=report.failed_node_ids,
        total_impacted=report.total_impacted,
        impacted=[
            FailureImpactResponse(node_id=impact.node_id, depth=impact.depth)
            for impact in report.impacted
        ],
    )
