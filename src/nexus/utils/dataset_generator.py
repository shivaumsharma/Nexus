"""
dataset_generator.py

Generates a synthetic enterprise dependency graph (nodes across every
NodeType, weighted edges across every DependencyType, no self-loops or
duplicate parallel edges of the same type). Node/edge *specs* are
generated separately from Graph *construction* so callers -- notably
the benchmarking suite -- can time construction in isolation from data
generation.

Usable as a library (generate_graph) or as a CLI:

    python -m nexus.utils.dataset_generator --nodes 750 --edges 3500 \\
        --export data/synthetic_graph.json --seed 42

    python -m nexus.utils.dataset_generator --nodes 750 --edges 3500 --seed-db
"""

from __future__ import annotations

import argparse
import asyncio
import json
import random
from pathlib import Path
from typing import NamedTuple

from nexus.graph.edge import DependencyType, Edge
from nexus.graph.graph import Graph
from nexus.graph.node import Node, NodeType

DEFAULT_NODE_COUNT = 750
DEFAULT_EDGE_COUNT = 3500


class NodeSpec(NamedTuple):
    id: str
    name: str
    node_type: NodeType


class EdgeSpec(NamedTuple):
    source_id: str
    target_id: str
    dependency_type: DependencyType
    weight: float


def generate_node_specs(node_count: int, rng: random.Random) -> list[NodeSpec]:
    node_types = list(NodeType)
    specs = []

    for i in range(node_count):
        node_type = node_types[i % len(node_types)]
        specs.append(
            NodeSpec(
                id=f"{node_type.value}-{i:05d}",
                name=f"{node_type.value.replace('_', ' ').title()} {i:05d}",
                node_type=node_type,
            )
        )

    return specs


def generate_edge_specs(
    node_ids: list[str], edge_count: int, rng: random.Random, acyclic_bias: float = 0.8
) -> list[EdgeSpec]:
    """
    Pick random (source, target, dependency_type) triples, skipping
    self-loops and duplicates. Edges are biased (acyclic_bias of the
    time) to point from a later-generated node to an earlier one, so the
    result resembles a layered enterprise dependency stack. acyclic_bias
    of 1.0 guarantees a DAG (every edge points strictly "backward"),
    which topological_sort requires; the default of 0.8 leaves room for
    occasional real-world-style circular dependencies.
    """

    dependency_types = list(DependencyType)
    seen: set[tuple[str, str, DependencyType]] = set()
    specs: list[EdgeSpec] = []

    node_count = len(node_ids)
    max_attempts = max(edge_count * 20, 1000)
    attempts = 0

    while len(specs) < edge_count and attempts < max_attempts:
        attempts += 1
        i, j = rng.sample(range(node_count), 2)
        if i < j and (acyclic_bias >= 1.0 or rng.random() < acyclic_bias):
            i, j = j, i

        source_id, target_id = node_ids[i], node_ids[j]
        dependency_type = rng.choice(dependency_types)
        key = (source_id, target_id, dependency_type)
        if key in seen:
            continue

        seen.add(key)
        specs.append(
            EdgeSpec(
                source_id=source_id,
                target_id=target_id,
                dependency_type=dependency_type,
                weight=round(rng.uniform(0.5, 5.0), 2),
            )
        )

    return specs


def build_graph(node_specs: list[NodeSpec], edge_specs: list[EdgeSpec]) -> Graph:
    """The part of dataset generation worth benchmarking in isolation."""

    graph = Graph()

    for node_spec in node_specs:
        graph.add_node(Node(id=node_spec.id, name=node_spec.name, node_type=node_spec.node_type))

    for edge_spec in edge_specs:
        graph.add_edge(
            Edge(
                source_id=edge_spec.source_id,
                target_id=edge_spec.target_id,
                dependency_type=edge_spec.dependency_type,
                weight=edge_spec.weight,
            )
        )

    return graph


def generate_specs(
    node_count: int, edge_count: int, seed: int | None = None, acyclic_bias: float = 0.8
) -> tuple[list[NodeSpec], list[EdgeSpec]]:
    rng = random.Random(seed)
    node_specs = generate_node_specs(node_count, rng)
    edge_specs = generate_edge_specs(
        [spec.id for spec in node_specs], edge_count, rng, acyclic_bias=acyclic_bias
    )
    return node_specs, edge_specs


def generate_graph(
    node_count: int, edge_count: int, seed: int | None = None, acyclic_bias: float = 0.8
) -> Graph:
    node_specs, edge_specs = generate_specs(node_count, edge_count, seed, acyclic_bias)
    return build_graph(node_specs, edge_specs)


def export_to_json(node_specs: list[NodeSpec], edge_specs: list[EdgeSpec], path: Path) -> None:
    payload = {
        "nodes": [
            {"id": spec.id, "name": spec.name, "node_type": spec.node_type.value, "metadata": {}}
            for spec in node_specs
        ],
        "edges": [
            {
                "source_id": spec.source_id,
                "target_id": spec.target_id,
                "dependency_type": spec.dependency_type.value,
                "weight": spec.weight,
            }
            for spec in edge_specs
        ],
    }
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2))


async def seed_database(node_specs: list[NodeSpec], edge_specs: list[EdgeSpec]) -> None:
    from nexus.db.session import AsyncSessionLocal, init_db
    from nexus.repositories import graph_repository as repo

    await init_db()

    async with AsyncSessionLocal() as session:
        for node_spec in node_specs:
            node = Node(id=node_spec.id, name=node_spec.name, node_type=node_spec.node_type)
            await repo.create_node(session, node)

        for edge_spec in edge_specs:
            await repo.create_edge(
                session,
                Edge(
                    source_id=edge_spec.source_id,
                    target_id=edge_spec.target_id,
                    dependency_type=edge_spec.dependency_type,
                    weight=edge_spec.weight,
                ),
            )

        await session.commit()


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Generate a synthetic Nexus dependency graph.")
    parser.add_argument("--nodes", type=int, default=DEFAULT_NODE_COUNT)
    parser.add_argument("--edges", type=int, default=DEFAULT_EDGE_COUNT)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--export", type=Path, default=None, help="Write the graph to a JSON file.")
    parser.add_argument(
        "--seed-db", action="store_true", help="Persist the graph via the repository layer."
    )
    return parser.parse_args()


def main() -> None:
    args = _parse_args()
    node_specs, edge_specs = generate_specs(args.nodes, args.edges, args.seed)

    print(f"Generated {len(node_specs)} nodes and {len(edge_specs)} edges.")

    if args.export:
        export_to_json(node_specs, edge_specs, args.export)
        print(f"Exported to {args.export}")

    if args.seed_db:
        asyncio.run(seed_database(node_specs, edge_specs))
        print("Seeded database.")

    if not args.export and not args.seed_db:
        print("Nothing to do: pass --export PATH and/or --seed-db.")


if __name__ == "__main__":
    main()
