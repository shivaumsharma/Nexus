from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.api.deps import require_role
from nexus.api.schemas.graph import (
    ComponentsResponse,
    CycleResponse,
    EdgeCreateRequest,
    EdgeResponse,
    GraphImportRequest,
    GraphImportResponse,
    MaxFlowResponse,
    NodeCreateRequest,
    NodeResponse,
    TraversalResponse,
    WeightedPathResponse,
)
from nexus.core.rbac import Role
from nexus.db.session import get_db
from nexus.graph.edge import DependencyType
from nexus.services import graph_service, import_service

router = APIRouter(prefix="/graph", tags=["graph"])


@router.post(
    "/nodes",
    response_model=NodeResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_role(Role.ANALYST))],
)
async def create_node(
    payload: NodeCreateRequest, session: AsyncSession = Depends(get_db)
) -> NodeResponse:
    node = await graph_service.create_node(
        session, payload.id, payload.name, payload.node_type, payload.metadata
    )
    await session.commit()
    return NodeResponse.from_domain(node)


@router.get(
    "/nodes", response_model=list[NodeResponse], dependencies=[Depends(require_role(Role.VIEWER))]
)
async def list_nodes(session: AsyncSession = Depends(get_db)) -> list[NodeResponse]:
    nodes = await graph_service.list_nodes(session)
    return [NodeResponse.from_domain(node) for node in nodes]


@router.get(
    "/nodes/{node_id}",
    response_model=NodeResponse,
    dependencies=[Depends(require_role(Role.VIEWER))],
)
async def get_node(node_id: str, session: AsyncSession = Depends(get_db)) -> NodeResponse:
    node = await graph_service.get_node(session, node_id)
    return NodeResponse.from_domain(node)


@router.delete(
    "/nodes/{node_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_role(Role.ANALYST))],
)
async def delete_node(node_id: str, session: AsyncSession = Depends(get_db)) -> None:
    await graph_service.delete_node(session, node_id)
    await session.commit()


@router.get(
    "/nodes/{node_id}/neighbors",
    response_model=list[NodeResponse],
    dependencies=[Depends(require_role(Role.VIEWER))],
)
async def get_neighbors(
    node_id: str, session: AsyncSession = Depends(get_db)
) -> list[NodeResponse]:
    neighbors = await graph_service.get_neighbors(session, node_id)
    return [NodeResponse.from_domain(node) for node in neighbors]


@router.post(
    "/edges",
    response_model=EdgeResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_role(Role.ANALYST))],
)
async def create_edge(
    payload: EdgeCreateRequest, session: AsyncSession = Depends(get_db)
) -> EdgeResponse:
    edge = await graph_service.create_edge(
        session, payload.source_id, payload.target_id, payload.dependency_type, payload.weight
    )
    await session.commit()
    return EdgeResponse.from_domain(edge)


@router.get(
    "/edges", response_model=list[EdgeResponse], dependencies=[Depends(require_role(Role.VIEWER))]
)
async def list_edges(session: AsyncSession = Depends(get_db)) -> list[EdgeResponse]:
    edges = await graph_service.list_edges(session)
    return [EdgeResponse.from_domain(edge) for edge in edges]


@router.delete(
    "/edges",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_role(Role.ANALYST))],
)
async def delete_edge(
    source_id: str,
    target_id: str,
    dependency_type: DependencyType,
    session: AsyncSession = Depends(get_db),
) -> None:
    await graph_service.delete_edge(session, source_id, target_id, dependency_type)
    await session.commit()


@router.post(
    "/import",
    response_model=GraphImportResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_role(Role.ANALYST))],
)
async def import_graph(
    payload: GraphImportRequest, session: AsyncSession = Depends(get_db)
) -> GraphImportResponse:
    graph = await import_service.import_graph(session, payload.model_dump())
    await session.commit()
    return GraphImportResponse(nodes_added=len(graph), edges_added=len(graph.edges))


@router.get(
    "/traverse/bfs",
    response_model=TraversalResponse,
    dependencies=[Depends(require_role(Role.VIEWER))],
)
async def bfs(start_id: str, session: AsyncSession = Depends(get_db)) -> TraversalResponse:
    return TraversalResponse(node_ids=await graph_service.run_bfs(session, start_id))


@router.get(
    "/traverse/dfs",
    response_model=TraversalResponse,
    dependencies=[Depends(require_role(Role.VIEWER))],
)
async def dfs(
    start_id: str, postorder: bool = False, session: AsyncSession = Depends(get_db)
) -> TraversalResponse:
    return TraversalResponse(node_ids=await graph_service.run_dfs(session, start_id, postorder))


@router.get(
    "/traverse/shortest-path",
    response_model=TraversalResponse,
    dependencies=[Depends(require_role(Role.VIEWER))],
)
async def shortest_path(
    start_id: str, target_id: str, session: AsyncSession = Depends(get_db)
) -> TraversalResponse:
    path = await graph_service.run_shortest_path(session, start_id, target_id)
    if path is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No path from '{start_id}' to '{target_id}'.",
        )
    return TraversalResponse(node_ids=path)


@router.get(
    "/traverse/shortest-path-weighted",
    response_model=WeightedPathResponse,
    dependencies=[Depends(require_role(Role.VIEWER))],
)
async def shortest_path_weighted(
    start_id: str, target_id: str, session: AsyncSession = Depends(get_db)
) -> WeightedPathResponse:
    result = await graph_service.run_weighted_shortest_path(session, start_id, target_id)
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No path from '{start_id}' to '{target_id}'.",
        )
    return WeightedPathResponse(node_ids=result.node_ids, total_cost=result.total_cost)


@router.get(
    "/max-flow",
    response_model=MaxFlowResponse,
    dependencies=[Depends(require_role(Role.VIEWER))],
)
async def max_flow(
    source_id: str, sink_id: str, session: AsyncSession = Depends(get_db)
) -> MaxFlowResponse:
    result = await graph_service.run_max_flow(session, source_id, sink_id)
    return MaxFlowResponse(
        source_id=source_id,
        sink_id=sink_id,
        max_flow=result.max_flow,
        min_cut_edges=[EdgeResponse.from_domain(e) for e in result.min_cut_edges],
    )


@router.get(
    "/topological-sort",
    response_model=TraversalResponse,
    dependencies=[Depends(require_role(Role.VIEWER))],
)
async def topological_sort(session: AsyncSession = Depends(get_db)) -> TraversalResponse:
    return TraversalResponse(node_ids=await graph_service.run_topological_sort(session))


@router.get(
    "/cycle", response_model=CycleResponse, dependencies=[Depends(require_role(Role.VIEWER))]
)
async def cycle(session: AsyncSession = Depends(get_db)) -> CycleResponse:
    found = await graph_service.run_cycle_check(session)
    return CycleResponse(has_cycle=found is not None, cycle=found)


@router.get(
    "/components/weak",
    response_model=ComponentsResponse,
    dependencies=[Depends(require_role(Role.VIEWER))],
)
async def weak_components(session: AsyncSession = Depends(get_db)) -> ComponentsResponse:
    components = await graph_service.run_weakly_connected_components(session)
    return ComponentsResponse(components=components)


@router.get(
    "/components/strong",
    response_model=ComponentsResponse,
    dependencies=[Depends(require_role(Role.VIEWER))],
)
async def strong_components(session: AsyncSession = Depends(get_db)) -> ComponentsResponse:
    components = await graph_service.run_strongly_connected_components(session)
    return ComponentsResponse(components=components)
