from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.api.caching import cached_response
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
    payload: CascadingFailureRequest, request: Request, session: AsyncSession = Depends(get_db)
) -> Response:
    dependency_types = set(payload.dependency_types) if payload.dependency_types else None

    async def compute() -> CascadingFailureResponse:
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

    params = {"node": payload.failed_node_id, "types": sorted(dependency_types or [])}
    return await cached_response(request, session, "cascading_failure", params, compute)


@router.post(
    "/compound-failure",
    response_model=CompoundFailureResponse,
    dependencies=[Depends(require_role(Role.VIEWER))],
)
async def compound_failure(
    payload: CompoundFailureRequest, request: Request, session: AsyncSession = Depends(get_db)
) -> Response:
    dependency_types = set(payload.dependency_types) if payload.dependency_types else None

    async def compute() -> CompoundFailureResponse:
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

    # Not sorted: the order of the failed nodes affects the order of the result.
    params = {"nodes": payload.failed_node_ids, "types": sorted(dependency_types or [])}
    return await cached_response(request, session, "compound_failure", params, compute)
