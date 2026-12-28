"""
graph_repository.py

Translates between the persisted ORM rows (NodeORM/EdgeORM) and the
framework-free domain model (Graph/Node/Edge), so the service layer
never has to think about SQLAlchemy and the domain layer never has to
think about persistence.
"""

from __future__ import annotations

import asyncio
from uuid import uuid4
from weakref import WeakValueDictionary

from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.core.config import get_settings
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
from nexus.models.graph_state import GRAPH_STATE_ID, GraphStateORM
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


async def get_graph_version(session: AsyncSession) -> str | None:
    """Return the token that changes on every graph write, or None before the first one."""

    result = await session.execute(
        select(GraphStateORM.version).where(GraphStateORM.id == GRAPH_STATE_ID)
    )
    return result.scalar_one_or_none()


async def _mark_graph_changed(session: AsyncSession) -> None:
    """
    Give the graph a new version inside the caller's transaction, so the
    version and the change commit (or roll back) together.

    Every write calls this first. The row lock then makes concurrent graph
    writes take turns, so their duplicate checks see each other's rows.
    """

    version = uuid4().hex
    result = await session.execute(
        update(GraphStateORM)
        .where(GraphStateORM.id == GRAPH_STATE_ID)
        .values(version=version)
        .returning(GraphStateORM.id)
    )
    if result.scalar_one_or_none() is None:
        session.add(GraphStateORM(id=GRAPH_STATE_ID, version=version))
        await session.flush()


# The last graph loaded by this process and its version. Versions are random, so
# a graph can never be mistaken for another one, even from a different database.
_latest_graph: tuple[str, Graph] | None = None
_load_locks: WeakValueDictionary[str, asyncio.Lock] = WeakValueDictionary()


async def load_graph(session: AsyncSession) -> Graph:
    """
    Load the full persisted graph into an in-memory domain Graph. It is read
    again only after a change, and shared between requests, so callers must
    not modify it.
    """

    global _latest_graph

    version = await get_graph_version(session) if get_settings().cache_enabled else None
    if version is None:
        return await _read_graph(session)

    # Requests that arrive together after a change wait for one of them to load it.
    lock = _load_locks.setdefault(version, asyncio.Lock())
    async with lock:
        if _latest_graph is None or _latest_graph[0] != version:
            _latest_graph = (version, await _read_graph(session))
        return _latest_graph[1]


async def _read_graph(session: AsyncSession) -> Graph:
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


async def count_nodes(session: AsyncSession) -> int:
    return (await session.execute(select(func.count()).select_from(NodeORM))).scalar_one()


async def find_existing_ids(session: AsyncSession, node_ids: list[str]) -> set[str]:
    rows = await session.execute(select(NodeORM.id).where(NodeORM.id.in_(node_ids)))
    return set(rows.scalars())


async def get_node(session: AsyncSession, node_id: str) -> Node:
    row = await session.get(NodeORM, node_id)
    if row is None:
        raise NodeNotFoundError(f"Node '{node_id}' does not exist.")
    return _node_to_domain(row)


async def create_node(session: AsyncSession, node: Node) -> Node:
    await _mark_graph_changed(session)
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
    await _mark_graph_changed(session)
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
    await _mark_graph_changed(session)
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
    await _mark_graph_changed(session)
    row = await _find_edge_row(session, source_id, target_id, dependency_type)
    if row is None:
        raise EdgeNotFoundError(
            f"No '{dependency_type.value}' edge from '{source_id}' to '{target_id}' exists."
        )

    await session.delete(row)
    await session.flush()


async def import_graph(session: AsyncSession, graph: Graph) -> None:
    """Add every node and edge of graph in one go. No node may already exist."""

    await _mark_graph_changed(session)

    existing = await find_existing_ids(session, [node.id for node in graph.nodes])
    if existing:
        sample = ", ".join(f"'{node_id}'" for node_id in sorted(existing)[:5])
        raise DuplicateNodeError(f"{len(existing)} node(s) already exist, e.g. {sample}.")

    if graph.nodes:
        await session.execute(
            insert(NodeORM),
            [
                {
                    "id": node.id,
                    "name": node.name,
                    "node_type": node.node_type.value,
                    "node_metadata": node.metadata,
                }
                for node in graph.nodes
            ],
        )
    if graph.edges:
        await session.execute(
            insert(EdgeORM),
            [
                {
                    "source_id": edge.source_id,
                    "target_id": edge.target_id,
                    "dependency_type": edge.dependency_type.value,
                    "weight": edge.weight,
                }
                for edge in graph.edges
            ],
        )
