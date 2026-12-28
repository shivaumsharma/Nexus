# Graph Model

## Entities

### Node (`nexus.graph.node.Node`)

| Field | Type | Notes |
| --- | --- | --- |
| `id` | `str` | Unique, non-empty. |
| `name` | `str` | Non-empty display name. |
| `node_type` | `NodeType` | See below. |
| `metadata` | `dict[str, Any]` | Free-form, defaults to `{}`. |

`NodeType`: `BUSINESS_CAPABILITY`, `APPLICATION`, `SERVICE`, `DATABASE`, `CLOUD_RESOURCE`, `VENDOR` (enterprise IT), plus `RAW_MATERIAL`, `SUPPLIER`, `PROJECT`, `CUSTOMER` (physical/geopolitical supply chains -- see the BHEL demo).

### Edge (`nexus.graph.edge.Edge`)

| Field | Type | Notes |
| --- | --- | --- |
| `source_id` | `str` | The dependent (consumer). |
| `target_id` | `str` | The dependency. |
| `dependency_type` | `DependencyType` | See below. |
| `weight` | `float` | Must be `> 0`, defaults to `1.0`. |

`DependencyType`: `DEPENDS_ON`, `USES`, `HOSTED_ON`, `CONNECTS_TO`, `STORES_DATA_IN`, `AUTHENTICATES_WITH`, `OWNED_BY` (enterprise IT), plus `REQUIRES`, `SOURCED_FROM` (physical supply chains).

An edge reads as *source* `--[dependency_type]-->` *target*, i.e. **source depends on target**. Self-loops are rejected. Two nodes may have multiple parallel edges as long as each has a distinct `dependency_type`; a duplicate `(source, target, dependency_type)` triple is rejected.

### Graph (`nexus.graph.graph.Graph`)

A directed, weighted multigraph backed by both a forward adjacency list (`source_id -> outgoing edges`) and a reverse adjacency list (`target_id -> incoming edges`), so both "what does this depend on" and "what depends on this" are O(1) to look up.

Because dependency edges point from consumer to dependency, **failure propagates backward**: if a node fails, the nodes put at risk are found by walking *incoming* edges (`in_neighbors` / `get_in_edges_for_node`), not outgoing ones. `nexus.analysis.risk_analysis` and `nexus.simulation.cascading_failure` both rely on this, and `nexus.recommendation.mitigation` builds on `risk_analysis` in turn -- it also calls `nexus.algorithms.max_flow` directly (forward, source -> sink capacity) to quantify a dependent's bottleneck capacity on the node it depends on.

## Algorithm complexity

All algorithms in `nexus.algorithms` are implemented from scratch (stdlib `collections.deque` only) and are iterative rather than recursive, so they don't hit Python's recursion limit on large graphs.

| Algorithm | Function | Time | Space |
| --- | --- | --- | --- |
| BFS traversal | `bfs.bfs_traversal` | O(V + E) | O(V) |
| BFS shortest path | `bfs.shortest_path` | O(V + E) | O(V) |
| DFS preorder | `dfs.dfs_preorder` | O(V + E) | O(V) |
| DFS postorder | `dfs.dfs_postorder` | O(V + E) | O(V) |
| Cycle detection | `cycle_detection.find_cycle` | O(V + E) | O(V) |
| Topological sort | `topological_sort.topological_sort` | O(V + E) | O(V) |
| Weakly connected components | `connected_components.weakly_connected_components` | O(V + E) | O(V) |
| Strongly connected components (Tarjan's) | `connected_components.strongly_connected_components` | O(V + E) | O(V) |
| Weighted shortest path (Dijkstra) | `dijkstra.dijkstra_shortest_path` | O((V + E) log V) | O(V) |
| Max flow / min cut (Edmonds-Karp) | `max_flow.max_flow` | O(V·E²) | O(V + E) |
| Blast radius / criticality (single node) | `risk_analysis.compute_blast_radius` | O(V + E) | O(V) |
| Risk ranking (whole graph) | `risk_analysis.rank_nodes_by_risk` | O(V·(V + E)) | O(V) |
| Weighted risk ranking (criticality × real-world likelihood) | `risk_analysis.rank_nodes_by_weighted_risk` | O(V·(V + E)) | O(V) |
| Cascading failure simulation (single node) | `cascading_failure.simulate_cascading_failure` | O(V + E) | O(V) |
| Compound failure simulation (multiple nodes at once) | `cascading_failure.simulate_compound_failure` | O(V + E) | O(V) |
| Mitigation recommendations (per SPOF: recompute criticality on a redirected-edge clone + a max-flow bottleneck call) | `mitigation.recommend_mitigations` | O(S·(V·(V + E) + V·E²)), S = number of SPOFs | O(V + E) |

`rank_nodes_by_risk` runs a full backward BFS per node, so it's quadratic in graph size; that's fine at the enterprise scale Nexus targets (hundreds to low thousands of nodes) but would need condensing SCCs first to stay fast on much larger graphs.

`Graph.add_edge` is O(out-degree(source)) (it only needs to check the source node's own outgoing edges for a duplicate), not O(E) — run `python benchmarks/run_benchmarks.py` to measure construction throughput up to 10,000 nodes / 50,000 edges (it writes the results to `benchmarks/results.md`).
