import pytest

from nexus.graph.edge import DependencyType, Edge


def test_create_valid_edge() -> None:
    edge = Edge(
        source_id="service-payment",
        target_id="database-postgres",
        dependency_type=DependencyType.USES,
    )

    assert edge.source_id == "service-payment"
    assert edge.target_id == "database-postgres"
    assert edge.dependency_type == DependencyType.USES
    assert edge.weight == 1.0


def test_empty_source_node_raises_error() -> None:
    with pytest.raises(ValueError):
        Edge(
            source_id="",
            target_id="database-postgres",
            dependency_type=DependencyType.USES,
        )


def test_empty_target_node_raises_error() -> None:
    with pytest.raises(ValueError):
        Edge(
            source_id="service-payment",
            target_id="",
            dependency_type=DependencyType.USES,
        )


def test_self_loop_raises_error() -> None:
    with pytest.raises(ValueError):
        Edge(
            source_id="service-payment",
            target_id="service-payment",
            dependency_type=DependencyType.USES,
        )


def test_invalid_dependency_type_raises_error() -> None:
    with pytest.raises(TypeError):
        Edge(
            source_id="service-payment",
            target_id="database-postgres",
            dependency_type="USES",  # type: ignore
        )


def test_negative_weight_raises_error() -> None:
    with pytest.raises(ValueError):
        Edge(
            source_id="service-payment",
            target_id="database-postgres",
            dependency_type=DependencyType.USES,
            weight=-5,
        )


def test_zero_weight_raises_error() -> None:
    with pytest.raises(ValueError):
        Edge(
            source_id="service-payment",
            target_id="database-postgres",
            dependency_type=DependencyType.USES,
            weight=0,
        )