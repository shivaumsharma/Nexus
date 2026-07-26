"""
graph_service.py

Application-layer orchestration for the graph API: CRUD delegates to
repositories.graph_repository, traversal/analysis endpoints load the
full persisted graph into the framework-free domain model and run the
from-scratch algorithms in nexus.algorithms over it.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from nexus.algorithms import bfs, connected_components, cycle_detection, dfs
from nexus.algorithms.dijkstra import WeightedPath, dijkstra_shortest_path
from nexus.algorithms.max_flow import MaxFlowResult
from nexus.algorithms.max_flow import max_flow as run_max_flow_algorithm
from nexus.algorithms.topological_sort import topological_sort as run_topological_sort_algorithm
from nexus.graph.edge import DependencyType, Edge
from nexus.graph.node import Node, NodeType
from nexus.repositories import graph_repository as repo


async def create_node(
    session: AsyncSession,
    node_id: str,
    name: str,
    node_type: NodeType,
    metadata: dict | None = None,
) -> Node:
    node = Node(id=node_id, name=name, node_type=node_type, metadata=metadata or {})
    return await repo.create_node(session, node)


async def get_node(session: AsyncSession, node_id: str) -> Node:
    return await repo.get_node(session, node_id)


async def list_nodes(session: AsyncSession) -> list[Node]:
    return await repo.list_nodes(session)


async def delete_node(session: AsyncSession, node_id: str) -> None:
    await repo.delete_node(session, node_id)


async def create_edge(
    session: AsyncSession,
    source_id: str,
    target_id: str,
    dependency_type: DependencyType,
    weight: float = 1.0,
) -> Edge:
    edge = Edge(
        source_id=source_id, target_id=target_id, dependency_type=dependency_type, weight=weight
    )
    return await repo.create_edge(session, edge)


async def list_edges(session: AsyncSession) -> list[Edge]:
    return await repo.list_edges(session)


async def delete_edge(
    session: AsyncSession, source_id: str, target_id: str, dependency_type: DependencyType
) -> None:
    await repo.delete_edge(session, source_id, target_id, dependency_type)


async def get_neighbors(session: AsyncSession, node_id: str) -> list[Node]:
    graph = await repo.load_graph(session)
    return graph.get_neighbors(node_id)


async def run_bfs(session: AsyncSession, start_id: str) -> list[str]:
    graph = await repo.load_graph(session)
    return bfs.bfs_traversal(graph, start_id)


async def run_shortest_path(
    session: AsyncSession, start_id: str, target_id: str
) -> list[str] | None:
    graph = await repo.load_graph(session)
    return bfs.shortest_path(graph, start_id, target_id)


async def run_dfs(session: AsyncSession, start_id: str, postorder: bool = False) -> list[str]:
    graph = await repo.load_graph(session)
    return dfs.dfs_postorder(graph, start_id) if postorder else dfs.dfs_preorder(graph, start_id)


async def run_topological_sort(session: AsyncSession) -> list[str]:
    graph = await repo.load_graph(session)
    return run_topological_sort_algorithm(graph)


async def run_cycle_check(session: AsyncSession) -> list[str] | None:
    graph = await repo.load_graph(session)
    return cycle_detection.find_cycle(graph)


async def run_weakly_connected_components(session: AsyncSession) -> list[list[str]]:
    graph = await repo.load_graph(session)
    return connected_components.weakly_connected_components(graph)


async def run_strongly_connected_components(session: AsyncSession) -> list[list[str]]:
    graph = await repo.load_graph(session)
    return connected_components.strongly_connected_components(graph)


async def run_weighted_shortest_path(
    session: AsyncSession, start_id: str, target_id: str
) -> WeightedPath | None:
    graph = await repo.load_graph(session)
    return dijkstra_shortest_path(graph, start_id, target_id)


async def run_max_flow(session: AsyncSession, source_id: str, sink_id: str) -> MaxFlowResult:
    graph = await repo.load_graph(session)
    return run_max_flow_algorithm(graph, source_id, sink_id)
