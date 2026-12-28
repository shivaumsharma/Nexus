"""
import_service.py

Adds a whole graph at once. If VALIDATOR_URL is set, the Go validator checks
the file first and reports every problem in it. The domain Graph then
enforces the same rules again, so nothing invalid is stored either way.
"""

from __future__ import annotations

import json
from typing import Any

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from nexus.core.config import get_settings
from nexus.graph.edge import DependencyType, Edge
from nexus.graph.graph import Graph
from nexus.graph.node import Node, NodeType
from nexus.repositories import graph_repository as repo

_MAX_NAME_LENGTH = 255  # same as the database columns


class InvalidImportError(Exception):
    def __init__(self, problems: list[dict[str, str]], total: int) -> None:
        super().__init__(f"The import has {total} problem(s).")
        self.problems = problems


class ValidatorUnavailableError(Exception):
    """The configured validator could not be reached or gave an unusable answer."""


async def _validate_remotely(url: str, payload: dict[str, Any]) -> None:
    body = {
        "nodes": [{k: node[k] for k in ("id", "name", "node_type")} for node in payload["nodes"]],
        "edges": payload["edges"],
        "node_types": list(NodeType),
        "dependency_types": list(DependencyType),
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(f"{url.rstrip('/')}/validate", json=body)
        response.raise_for_status()
        report = response.json()
        valid, problems, total = report["valid"], report["problems"], report["total_problems"]
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
        raise ValidatorUnavailableError("The import validator is not available.") from exc
    if not valid:
        raise InvalidImportError(problems, total)


def _check_text(field: str, value: str) -> None:
    if len(value) > _MAX_NAME_LENGTH or "\x00" in value:
        raise ValueError(
            f"{field} must be at most {_MAX_NAME_LENGTH} characters, without null characters."
        )


def _build_graph(payload: dict[str, Any]) -> Graph:
    graph = Graph()
    path = ""
    try:
        for i, node in enumerate(payload["nodes"]):
            path = f"nodes[{i}]"
            _check_text("id", node["id"])
            _check_text("name", node["name"])
            graph.add_node(Node(**node | {"node_type": NodeType(node["node_type"])}))
        for i, edge in enumerate(payload["edges"]):
            path = f"edges[{i}]"
            graph.add_edge(
                Edge(**edge | {"dependency_type": DependencyType(edge["dependency_type"])})
            )
    except ValueError as exc:  # every GraphError raised here is a ValueError too
        raise InvalidImportError([{"path": path, "message": str(exc)}], 1) from exc
    return graph


async def import_graph(session: AsyncSession, payload: dict[str, Any]) -> Graph:
    try:
        json.dumps(payload, allow_nan=False)
    except ValueError as exc:
        problem = {"path": "", "message": "NaN and Infinity are not allowed."}
        raise InvalidImportError([problem], 1) from exc

    validator_url = get_settings().validator_url
    if validator_url:
        await _validate_remotely(validator_url, payload)
    graph = _build_graph(payload)
    await repo.import_graph(session, graph)
    return graph
