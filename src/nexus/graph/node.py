"""
node.py

Defines the Node entity used by the Nexus dependency graph.
A Node represents a single entity in whatever dependency network is
being modeled -- this started as enterprise IT assets (an application,
service, database, cloud resource, vendor, or business capability), and
extends to physical supply chains just as well (a raw material, a
supplier, a project/program that consumes materials, or the end
customer depending on that project).
"""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class NodeType(StrEnum):
    """
    Represents the supported entity types.
    """

    # Enterprise IT dependency graph
    BUSINESS_CAPABILITY = "business_capability"
    APPLICATION = "application"
    SERVICE = "service"
    DATABASE = "database"
    CLOUD_RESOURCE = "cloud_resource"
    VENDOR = "vendor"

    # Physical / geopolitical supply-chain graph
    RAW_MATERIAL = "raw_material"
    SUPPLIER = "supplier"
    PROJECT = "project"
    CUSTOMER = "customer"


@dataclass(slots=True)
class Node:
    """
    Represents a single node in the enterprise dependency graph.

    A Node is intentionally lightweight.
    It only stores information about itself and has no knowledge
    of the graph it belongs to or any connected nodes.
    """

    id: str
    name: str
    node_type: NodeType
    metadata: dict[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        """
        Perform basic validation after initialization.
        """

        if not self.id.strip():
            raise ValueError("Node id cannot be empty.")

        if not self.name.strip():
            raise ValueError("Node name cannot be empty.")

        if not isinstance(self.node_type, NodeType):
            raise TypeError("node_type must be an instance of NodeType.")

    def __str__(self) -> str:
        """
        Human-readable representation of the node.
        """

        return (
            f"{self.node_type.value}: "
            f"{self.name} ({self.id})"
        )

    @property
    def label(self) -> str:
        """
        Returns a concise display label.

        Useful for UI rendering and graph visualization.
        """

        return self.name

    @property
    def metadata_count(self) -> int:
        """
        Returns the number of metadata fields.
        """

        return len(self.metadata)