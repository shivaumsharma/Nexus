"""
edge.py

Defines the Edge entity used by the Nexus dependency graph.
An Edge represents a single directed, weighted dependency relationship
between two enterprise assets.
"""

from dataclasses import dataclass
from enum import StrEnum


class DependencyType(StrEnum):
    """
    Represents the supported kinds of dependency relationships.
    """

    # Enterprise IT dependency graph
    DEPENDS_ON = "depends_on"
    USES = "uses"
    HOSTED_ON = "hosted_on"
    CONNECTS_TO = "connects_to"
    STORES_DATA_IN = "stores_data_in"
    AUTHENTICATES_WITH = "authenticates_with"
    OWNED_BY = "owned_by"

    # Physical / geopolitical supply-chain graph
    REQUIRES = "requires"
    SOURCED_FROM = "sourced_from"


@dataclass(slots=True)
class Edge:
    """
    Represents a single directed, weighted edge in the enterprise
    dependency graph.

    An Edge is intentionally lightweight. It only stores information
    about the relationship itself and has no knowledge of the graph
    it belongs to.
    """

    source_id: str
    target_id: str
    dependency_type: DependencyType
    weight: float = 1.0

    def __post_init__(self) -> None:
        """
        Perform basic validation after initialization.
        """

        if not self.source_id.strip():
            raise ValueError("Source node id cannot be empty.")

        if not self.target_id.strip():
            raise ValueError("Target node id cannot be empty.")

        if self.source_id == self.target_id:
            raise ValueError("Self-loops are not allowed.")

        if not isinstance(self.dependency_type, DependencyType):
            raise TypeError("dependency_type must be an instance of DependencyType.")

        if self.weight <= 0:
            raise ValueError("Edge weight must be greater than zero.")

    def __str__(self) -> str:
        """
        Human-readable representation of the edge.
        """

        return (
            f"{self.source_id}"
            f"--[{self.dependency_type.value}, weight={self.weight}]-->"
            f"{self.target_id}"
        )
