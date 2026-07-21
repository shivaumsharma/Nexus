"""
graph_repository.py

Translates between the persisted ORM rows (NodeORM/EdgeORM) and the
framework-free domain model (Graph/Node/Edge), so the service layer
never has to think about SQLAlchemy and the domain layer never has to
think about persistence.
"""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.graph.edge import DependencyType, Edge
from nexus.graph.exceptions import (
    DuplicateEdgeError,
    DuplicateNodeError,
    EdgeNotFoundError,
    NodeNotFoundError,
)
from nexus.graph.graph import Graph
from nexus.graph.node import Node, NodeType
from nexus.models.edge import EdgeORM
from nexus.models.node import NodeORM


def _node_to_domain(row: NodeORM) -> Node:
    return Node(
        id=row.id,
        name=row.name,
        node_type=NodeType(row.node_type),
        metadata=dict(row.node_metadata or {}),
    )


def _edge_to_domain(row: EdgeORM) -> Edge:
    return Edge(
        source_id=row.source_id,
        target_id=row.target_id,
        dependency_type=DependencyType(row.dependency_type),
        weight=row.weight,
    )


async def load_graph(session: AsyncSession) -> Graph:
    """Load the full persisted graph into an in-memory domain Graph."""

    graph = Graph()

    for node_row in (await session.execute(select(NodeORM))).scalars().all():
        graph.add_node(_node_to_domain(node_row))

    for edge_row in (await session.execute(select(EdgeORM))).scalars().all():
        graph.add_edge(_edge_to_domain(edge_row))

    return graph


async def list_nodes(session: AsyncSession) -> list[Node]:
    rows = (await session.execute(select(NodeORM))).scalars().all()
    return [_node_to_domain(row) for row in rows]


async def list_edges(session: AsyncSession) -> list[Edge]:
    rows = (await session.execute(select(EdgeORM))).scalars().all()
    return [_edge_to_domain(row) for row in rows]


async def get_node(session: AsyncSession, node_id: str) -> Node:
    row = await session.get(NodeORM, node_id)
    if row is None:
        raise NodeNotFoundError(f"Node '{node_id}' does not exist.")
    return _node_to_domain(row)


async def create_node(session: AsyncSession, node: Node) -> Node:
    if await session.get(NodeORM, node.id) is not None:
        raise DuplicateNodeError(f"Node '{node.id}' already exists.")

    row = NodeORM(
        id=node.id,
        name=node.name,
        node_type=node.node_type.value,
        node_metadata=dict(node.metadata),
    )
    session.add(row)
    await session.flush()
    return node


async def delete_node(session: AsyncSession, node_id: str) -> None:
    row = await session.get(NodeORM, node_id)
    if row is None:
        raise NodeNotFoundError(f"Node '{node_id}' does not exist.")

    await session.execute(
        delete(EdgeORM).where((EdgeORM.source_id == node_id) | (EdgeORM.target_id == node_id))
    )
    await session.delete(row)
    await session.flush()


async def _find_edge_row(
    session: AsyncSession, source_id: str, target_id: str, dependency_type: DependencyType
) -> EdgeORM | None:
    result = await session.execute(
        select(EdgeORM).where(
            EdgeORM.source_id == source_id,
            EdgeORM.target_id == target_id,
            EdgeORM.dependency_type == dependency_type.value,
        )
    )
    return result.scalar_one_or_none()


async def create_edge(session: AsyncSession, edge: Edge) -> Edge:
    if await session.get(NodeORM, edge.source_id) is None:
        raise NodeNotFoundError(f"Source node '{edge.source_id}' does not exist.")
    if await session.get(NodeORM, edge.target_id) is None:
        raise NodeNotFoundError(f"Target node '{edge.target_id}' does not exist.")

    existing = await _find_edge_row(session, edge.source_id, edge.target_id, edge.dependency_type)
    if existing is not None:
        raise DuplicateEdgeError(
            f"Edge '{edge.source_id}' -[{edge.dependency_type.value}]-> "
            f"'{edge.target_id}' already exists."
        )

    row = EdgeORM(
        source_id=edge.source_id,
        target_id=edge.target_id,
        dependency_type=edge.dependency_type.value,
        weight=edge.weight,
    )
    session.add(row)
    await session.flush()
    return edge


async def delete_edge(
    session: AsyncSession, source_id: str, target_id: str, dependency_type: DependencyType
) -> None:
    row = await _find_edge_row(session, source_id, target_id, dependency_type)
    if row is None:
        raise EdgeNotFoundError(
            f"No '{dependency_type.value}' edge from '{source_id}' to '{target_id}' exists."
        )

    await session.delete(row)
    await session.flush()
