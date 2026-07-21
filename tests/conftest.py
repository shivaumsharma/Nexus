from collections.abc import Callable, Iterable

import pytest

from nexus.graph.edge import DependencyType, Edge
from nexus.graph.graph import Graph
from nexus.graph.node import Node, NodeType

GraphFactory = Callable[[Iterable[str], Iterable[tuple[str, str]]], Graph]


def _make_graph(node_ids: Iterable[str], edges: Iterable[tuple[str, str]]) -> Graph:
    graph = Graph()

    for node_id in node_ids:
        graph.add_node(Node(id=node_id, name=node_id, node_type=NodeType.SERVICE))

    for source_id, target_id in edges:
        graph.add_edge(
            Edge(
                source_id=source_id,
                target_id=target_id,
                dependency_type=DependencyType.DEPENDS_ON,
            )
        )

    return graph


@pytest.fixture
def make_graph() -> GraphFactory:
    return _make_graph
