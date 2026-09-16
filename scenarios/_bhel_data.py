"""
_bhel_data.py

Loads the illustrative BHEL supply-chain dataset from
scripts/seed_bhel_demo.py (real business segments, projects, and a
2025-26 supplier risk narrative -- see that file's module docstring
for sourcing) and builds it as an in-memory Graph, so scenario tests
can exercise real-shaped domain data without a running API or DB.

The data is loaded directly from the seed script by file path rather
than copied, so this can never drift out of sync with it, and the
seed script itself is never imported as a package (it has no
__init__.py) or modified.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType

from nexus.graph.edge import DependencyType, Edge
from nexus.graph.graph import Graph
from nexus.graph.node import Node, NodeType

_SEED_SCRIPT_PATH = Path(__file__).resolve().parent.parent / "scripts" / "seed_bhel_demo.py"


def _load_seed_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("seed_bhel_demo", _SEED_SCRIPT_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


_seed = _load_seed_module()

SUPPLIERS = _seed.SUPPLIERS
MATERIALS = _seed.MATERIALS
PROJECTS = _seed.PROJECTS
CUSTOMERS = _seed.CUSTOMERS


def build_bhel_graph() -> Graph:
    """
    Build the real BHEL scenario as an in-memory Graph, using only the
    public Graph/Node/Edge API -- mirrors what seed_bhel_demo.py does
    over HTTP, but in-process so scenario tests can run without a
    live API or database.
    """

    graph = Graph()

    for node_id, name, metadata in SUPPLIERS:
        graph.add_node(Node(id=node_id, name=name, node_type=NodeType.SUPPLIER, metadata=metadata))

    for node_id, name, _supplier_id, description in MATERIALS:
        graph.add_node(
            Node(
                id=node_id,
                name=name,
                node_type=NodeType.RAW_MATERIAL,
                metadata={"description": description},
            )
        )

    for node_id, name, description, _material_ids in PROJECTS:
        graph.add_node(
            Node(
                id=node_id,
                name=name,
                node_type=NodeType.PROJECT,
                metadata={"description": description},
            )
        )

    for node_id, name, description, _project_ids in CUSTOMERS:
        graph.add_node(
            Node(
                id=node_id,
                name=name,
                node_type=NodeType.CUSTOMER,
                metadata={"description": description},
            )
        )

    for node_id, _name, supplier_id, _description in MATERIALS:
        graph.add_edge(Edge(node_id, supplier_id, DependencyType.SOURCED_FROM))

    for node_id, _name, _description, material_ids in PROJECTS:
        for material_id in material_ids:
            graph.add_edge(Edge(node_id, material_id, DependencyType.REQUIRES))

    for node_id, _name, _description, project_ids in CUSTOMERS:
        for project_id in project_ids:
            graph.add_edge(Edge(node_id, project_id, DependencyType.DEPENDS_ON))

    return graph
