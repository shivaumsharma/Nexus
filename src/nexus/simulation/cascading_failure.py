"""
cascading_failure.py

Simulates the blast radius of a node failing: every node that directly
or transitively depends on the failed node is impacted. Propagation
walks edges backward (from a node to the things that depend on it),
optionally restricted to a subset of DependencyType values so callers
can model "only hard runtime dependencies cascade" scenarios.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from nexus.graph.edge import DependencyType
from nexus.graph.exceptions import NodeNotFoundError
from nexus.graph.graph import Graph


@dataclass(frozen=True, slots=True)
class FailureImpact:
    """A single node impacted by a cascading failure, and how many hops away it is."""

    node_id: str
    depth: int


@dataclass(slots=True)
class CascadingFailureReport:
    """Result of simulating a cascading failure starting at failed_node_id."""

    failed_node_id: str
    impacted: list[FailureImpact] = field(default_factory=list)

    @property
    def total_impacted(self) -> int:
        return len(self.impacted)

    @property
    def impacted_node_ids(self) -> list[str]:
        return [impact.node_id for impact in self.impacted]


def simulate_cascading_failure(
    graph: Graph,
    failed_node_id: str,
    dependency_types: set[DependencyType] | None = None,
) -> CascadingFailureReport:
    """
    Simulate failed_node_id failing and return every node put at risk,
    in breadth-first (nearest-impact-first) order.

    If dependency_types is given, only edges whose dependency_type is in
    that set are treated as failure-propagating; all other edges are
    ignored during propagation (e.g. pass {DEPENDS_ON, STORES_DATA_IN}
    to model that an OWNED_BY relationship doesn't cause a runtime
    cascade).

    Time complexity: O(V + E).
    Space complexity: O(V).
    """

    if not graph.has_node(failed_node_id):
        raise NodeNotFoundError(f"Node '{failed_node_id}' does not exist.")

    visited: set[str] = {failed_node_id}
    impacted: list[FailureImpact] = []
    queue: deque[tuple[str, int]] = deque([(failed_node_id, 0)])

    while queue:
        current, depth = queue.popleft()

        for edge in graph.get_in_edges_for_node(current):
            if dependency_types is not None and edge.dependency_type not in dependency_types:
                continue

            if edge.source_id not in visited:
                visited.add(edge.source_id)
                impacted.append(FailureImpact(node_id=edge.source_id, depth=depth + 1))
                queue.append((edge.source_id, depth + 1))

    return CascadingFailureReport(failed_node_id=failed_node_id, impacted=impacted)


@dataclass(slots=True)
class CompoundFailureReport:
    """Result of simulating several nodes failing at once."""

    failed_node_ids: list[str]
    impacted: list[FailureImpact] = field(default_factory=list)

    @property
    def total_impacted(self) -> int:
        return len(self.impacted)

    @property
    def impacted_node_ids(self) -> list[str]:
        return [impact.node_id for impact in self.impacted]


def simulate_compound_failure(
    graph: Graph,
    failed_node_ids: list[str],
    dependency_types: set[DependencyType] | None = None,
) -> CompoundFailureReport:
    """
    Simulate several nodes failing simultaneously and return every node
    put at risk, in breadth-first (nearest-impact-first) order, where
    depth is the number of hops from the *nearest* failed node.

    Duplicate ids in failed_node_ids are ignored (order-preserving).

    Time complexity: O(V + E).
    Space complexity: O(V).
    """

    unique_failed_ids = list(dict.fromkeys(failed_node_ids))
    for node_id in unique_failed_ids:
        if not graph.has_node(node_id):
            raise NodeNotFoundError(f"Node '{node_id}' does not exist.")

    visited: set[str] = set(unique_failed_ids)
    impacted: list[FailureImpact] = []
    queue: deque[tuple[str, int]] = deque((node_id, 0) for node_id in unique_failed_ids)

    while queue:
        current, depth = queue.popleft()

        for edge in graph.get_in_edges_for_node(current):
            if dependency_types is not None and edge.dependency_type not in dependency_types:
                continue

            if edge.source_id not in visited:
                visited.add(edge.source_id)
                impacted.append(FailureImpact(node_id=edge.source_id, depth=depth + 1))
                queue.append((edge.source_id, depth + 1))

    return CompoundFailureReport(failed_node_ids=unique_failed_ids, impacted=impacted)
