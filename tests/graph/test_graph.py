import pytest

from nexus.graph.edge import DependencyType, Edge
from nexus.graph.graph import Graph
from nexus.graph.node import Node, NodeType


def test_create_empty_graph() -> None:
    graph = Graph()

    assert len(graph) == 0
    assert graph.nodes == []
    assert graph.edges == []


def test_add_single_node() -> None:
    graph = Graph()

    node = Node(
        id="service-payment",
        name="Payment Service",
        node_type=NodeType.SERVICE,
    )

    graph.add_node(node)

    assert len(graph) == 1
    assert graph.get_node("service-payment") == node


def test_duplicate_node_raises_error() -> None:
    graph = Graph()

    node = Node(
        id="service-payment",
        name="Payment Service",
        node_type=NodeType.SERVICE,
    )

    graph.add_node(node)

    with pytest.raises(ValueError):
        graph.add_node(node)


def test_add_valid_edge() -> None:
    graph = Graph()

    service = Node(
        id="service-payment",
        name="Payment Service",
        node_type=NodeType.SERVICE,
    )

    database = Node(
        id="database-postgres",
        name="PostgreSQL",
        node_type=NodeType.DATABASE,
    )

    graph.add_node(service)
    graph.add_node(database)

    edge = Edge(
        source_id="service-payment",
        target_id="database-postgres",
        dependency_type=DependencyType.USES,
    )

    graph.add_edge(edge)

    assert len(graph.edges) == 1


def test_add_edge_with_missing_source_node() -> None:
    graph = Graph()

    database = Node(
        id="database-postgres",
        name="PostgreSQL",
        node_type=NodeType.DATABASE,
    )

    graph.add_node(database)

    edge = Edge(
        source_id="service-payment",
        target_id="database-postgres",
        dependency_type=DependencyType.USES,
    )

    with pytest.raises(ValueError):
        graph.add_edge(edge)


def test_add_edge_with_missing_target_node() -> None:
    graph = Graph()

    service = Node(
        id="service-payment",
        name="Payment Service",
        node_type=NodeType.SERVICE,
    )

    graph.add_node(service)

    edge = Edge(
        source_id="service-payment",
        target_id="database-postgres",
        dependency_type=DependencyType.USES,
    )

    with pytest.raises(ValueError):
        graph.add_edge(edge)


def test_get_neighbors() -> None:
    graph = Graph()

    service = Node(
        id="service-payment",
        name="Payment Service",
        node_type=NodeType.SERVICE,
    )

    database = Node(
        id="database-postgres",
        name="PostgreSQL",
        node_type=NodeType.DATABASE,
    )

    graph.add_node(service)
    graph.add_node(database)

    graph.add_edge(
        Edge(
            source_id="service-payment",
            target_id="database-postgres",
            dependency_type=DependencyType.USES,
        )
    )

    neighbors = graph.get_neighbors("service-payment")

    assert len(neighbors) == 1
    assert neighbors[0] == database


def test_get_nonexistent_node_raises_error() -> None:
    graph = Graph()

    with pytest.raises(ValueError):
        graph.get_node("unknown-node")


def test_get_neighbors_of_nonexistent_node_raises_error() -> None:
    graph = Graph()

    with pytest.raises(ValueError):
        graph.get_neighbors("unknown-node")


def _build_service_db_graph() -> tuple[Graph, Node, Node]:
    graph = Graph()

    service = Node(
        id="service-payment",
        name="Payment Service",
        node_type=NodeType.SERVICE,
    )
    database = Node(
        id="database-postgres",
        name="PostgreSQL",
        node_type=NodeType.DATABASE,
    )

    graph.add_node(service)
    graph.add_node(database)
    graph.add_edge(
        Edge(
            source_id="service-payment",
            target_id="database-postgres",
            dependency_type=DependencyType.USES,
        )
    )

    return graph, service, database


def test_has_node() -> None:
    graph, service, _ = _build_service_db_graph()

    assert graph.has_node("service-payment") is True
    assert graph.has_node("unknown-node") is False
    assert "service-payment" in graph
    assert "unknown-node" not in graph


def test_has_edge() -> None:
    graph, _, _ = _build_service_db_graph()

    assert graph.has_edge("service-payment", "database-postgres") is True
    assert (
        graph.has_edge(
            "service-payment", "database-postgres", DependencyType.USES
        )
        is True
    )
    assert (
        graph.has_edge(
            "service-payment", "database-postgres", DependencyType.HOSTED_ON
        )
        is False
    )
    assert graph.has_edge("database-postgres", "service-payment") is False


def test_duplicate_edge_raises_error() -> None:
    graph, _, _ = _build_service_db_graph()

    with pytest.raises(ValueError):
        graph.add_edge(
            Edge(
                source_id="service-payment",
                target_id="database-postgres",
                dependency_type=DependencyType.USES,
            )
        )


def test_parallel_edges_of_different_type_are_allowed() -> None:
    graph, _, _ = _build_service_db_graph()

    graph.add_edge(
        Edge(
            source_id="service-payment",
            target_id="database-postgres",
            dependency_type=DependencyType.DEPENDS_ON,
        )
    )

    assert len(graph.edges) == 2


def test_get_edges_for_node() -> None:
    graph, _, _ = _build_service_db_graph()

    edges = graph.get_edges_for_node("service-payment")

    assert len(edges) == 1
    assert edges[0].target_id == "database-postgres"


def test_in_neighbors() -> None:
    graph, service, database = _build_service_db_graph()

    in_neighbors = graph.in_neighbors("database-postgres")

    assert in_neighbors == [service]
    assert graph.in_neighbors("service-payment") == []


def test_get_in_edges_for_node() -> None:
    graph, _, _ = _build_service_db_graph()

    in_edges = graph.get_in_edges_for_node("database-postgres")

    assert len(in_edges) == 1
    assert in_edges[0].source_id == "service-payment"


def test_remove_edge() -> None:
    graph, _, _ = _build_service_db_graph()

    graph.remove_edge("service-payment", "database-postgres")

    assert graph.edges == []
    assert graph.get_neighbors("service-payment") == []
    assert graph.in_neighbors("database-postgres") == []


def test_remove_nonexistent_edge_raises_error() -> None:
    graph, _, _ = _build_service_db_graph()

    with pytest.raises(ValueError):
        graph.remove_edge("database-postgres", "service-payment")


def test_remove_node_cleans_up_incident_edges() -> None:
    graph, service, database = _build_service_db_graph()

    graph.remove_node("database-postgres")

    assert len(graph) == 1
    assert graph.has_node("database-postgres") is False
    assert graph.edges == []
    assert graph.get_neighbors("service-payment") == []


def test_remove_nonexistent_node_raises_error() -> None:
    graph = Graph()

    with pytest.raises(ValueError):
        graph.remove_node("unknown-node")


def test_graph_repr() -> None:
    graph, _, _ = _build_service_db_graph()

    assert repr(graph) == "Graph(nodes=2, edges=1)"