import pytest

from nexus.graph.node import Node, NodeType


def test_create_valid_node() -> None:
    node = Node(id="service-payment", name="Payment Service", node_type=NodeType.SERVICE)
    assert node.id == "service-payment"
    assert node.name == "Payment Service"
    assert node.node_type == NodeType.SERVICE
    assert node.metadata == {}


def test_empty_node_id_raises_error() -> None:
    with pytest.raises(ValueError):
        Node(id="", name="Payment Services", node_type=NodeType.SERVICE)


def test_empty_node_name_raises_error() -> None:
    with pytest.raises(ValueError):
        Node(
            id="service-payment",
            name="",
            node_type=NodeType.SERVICE,
        )


def test_invalid_node_type_raises_error() -> None:
    with pytest.raises(TypeError):
        Node(id="service-payment", name="Payment Service", node_type="SERVICE")


def test_metadata_defaults_to_empty_dictionary() -> None:
    node = Node(id="database-1", name="PostgreSQL", node_type=NodeType.DATABASE)
    assert node.metadata == {}


def test_metadata_count_property() -> None:
    node = Node(
        id="service-1",
        name="payment service",
        node_type=NodeType.SERVICE,
        metadata={"owner": "Payments Team", "Environment": "Production"},
    )
    assert node.metadata_count == 2


def test_label_property() -> None:
    node = Node(id="vendor-1", name="Stripe", node_type=NodeType.VENDOR)
    assert node.label == "Stripe"
