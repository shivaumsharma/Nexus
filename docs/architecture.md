# Architecture

Nexus is organized as four layers, with dependencies pointing only inward (interface -> application -> infrastructure/domain -> nothing). The domain layer is completely framework-free: it doesn't import FastAPI or SQLAlchemy, so the graph engine and its algorithms can be tested and reasoned about in isolation, and could be reused outside a web API entirely.

```
                     ┌─────────────────────────────┐
                     │   interface (api/)          │  FastAPI app, routers, Pydantic schemas,
                     │                              │  JWT/RBAC dependencies
                     └──────────────┬───────────────┘
                                    │ depends on
                     ┌──────────────▼───────────────┐
                     │   application (services/)    │  Orchestrates repositories + domain
                     │                              │  algorithms for each API use case
                     └──────────────┬───────────────┘
                                    │ depends on
          ┌─────────────────────────┴────────────────────────┐
          │ infrastructure                                    │
          │  models/       SQLAlchemy ORM (NodeORM, EdgeORM,   │
          │                UserORM)                            │
          │  db/           async engine/session factory        │
          │  repositories/ ORM <-> domain Graph/Node/Edge       │
          │                translation                          │
          └─────────────────────────┬────────────────────────┘
                                    │ depends on
                     ┌──────────────▼───────────────┐
                     │   domain (framework-free)     │
                     │  graph/          Node, Edge, Graph
                     │  algorithms/     BFS, DFS, cycle detection,
                     │                  topological sort, components,
                     │                  Dijkstra, max-flow/min-cut
                     │  analysis/       risk/criticality scoring
                     │  simulation/     cascading failure (single + compound)
                     │  recommendation/ mitigation recommendations
                     └────────────────────────────────┘
```

`core/` (settings, JWT/password security, the `Role` enum) is cross-cutting and framework-light; `api/deps.py` composes `core.rbac.Role`/`role_at_least` with the current-user lookup to build the actual FastAPI `require_role(...)` dependency, so the RBAC *policy* stays framework-free even though its *enforcement* lives in the interface layer.

## Why this split

- **Domain layer never touches persistence.** `nexus.graph.Graph` and everything in `nexus.algorithms` / `nexus.analysis` / `nexus.simulation` / `nexus.recommendation` operate purely on in-memory dataclasses. This is what makes the "graph engine built from scratch" claim honest, and it's why `tests/graph`, `tests/algorithms`, `tests/analysis`, `tests/simulation`, and `tests/recommendation` need no database, no event loop, and run in well under a second.
- **Repositories are the only thing that knows both worlds.** `repositories/graph_repository.py` is the single place that translates `NodeORM`/`EdgeORM` rows into `Node`/`Edge`/`Graph` objects (`load_graph`) and back (`create_node`, `create_edge`, ...). Everything above it works with domain objects; everything below it works with ORM rows.
- **Services are the use-case boundary.** Each API endpoint corresponds to one service function (e.g. `graph_service.run_bfs`, `simulation_service.run_cascading_failure`, `analysis_service.run_risk_ranking`, `recommendation_service.run_mitigation_recommendations`). A service loads the graph via the repository, runs pure domain logic over it, and returns domain objects -- it never builds an HTTP response itself.
- **Routers only do HTTP concerns.** Request validation (Pydantic schemas), auth/RBAC enforcement (`Depends(require_role(...))`), and mapping domain exceptions to status codes (registered once in `api/main.py`, not scattered per-route) are the router's job.

## Request flow example: cascading failure simulation

1. `POST /simulation/cascading-failure` (`api/routers/simulation.py`) validates the body against `CascadingFailureRequest` and requires at least `VIEWER` role.
2. It calls `services/simulation_service.run_cascading_failure`.
3. The service calls `repositories/graph_repository.load_graph` to materialize the full persisted graph as an in-memory `Graph`.
4. The service calls `nexus.simulation.cascading_failure.simulate_cascading_failure`, pure domain logic with no knowledge of HTTP or SQL.
5. The router maps the resulting `CascadingFailureReport` dataclass to a `CascadingFailureResponse` Pydantic model.

## Error handling

Domain errors (`nexus.graph.exceptions.GraphError` and its subclasses -- `NodeNotFoundError`, `DuplicateEdgeError`, `GraphCycleError`, etc.) all subclass the closest builtin (`ValueError`/`TypeError`), so the pure domain test suite can assert against builtins while the API layer gets a richer taxonomy. `api/main.py` registers one FastAPI exception handler per error family (404 for not-found, 409 for duplicates, 400 for invalid/cyclic), so routers never need their own try/except for these -- only for cases like "no path exists" that aren't really an *error* in the domain sense.

## Persistence: SQLite locally, PostgreSQL in production

`core/config.Settings.database_url` defaults to a local SQLite file so the app runs with zero external setup. `docker-compose.yml` and CI point it at real PostgreSQL via `asyncpg`. Alembic migrations (`alembic/`) are written with portable column types so the same migration applies to both; `db/session.py` enables SQLite's `PRAGMA foreign_keys=ON` per connection since, unlike Postgres, SQLite doesn't enforce foreign keys by default.

## Caching, jobs and parallel runs

- **Cache.** `core/cache.py` stores finished JSON answers in Redis. `api/caching.py` builds the key from the query, its parameters and the graph version. The version lives in Postgres rather than Redis, because then it commits together with the change it describes.
- **One graph per version.** `graph_repository.load_graph` returns the same `Graph` object until the version changes. Requests share it, so nothing may modify it.
- **Writes take turns.** Every graph write updates the version row first, which locks it until the commit. Two people adding the same node at once get one 201 and one 409.
- **Jobs.** `jobs/queue.py` holds what the API and the worker share, `jobs/tasks.py` does the work, and `jobs/__main__.py` starts the worker. Jobs are stored as JSON instead of arq's default pickle, so reading Redis can't run code.
- **Parallel runs.** `simulation/parallel.py` calls the same `simulate_compound_failure` as the API, in several processes.

The measurements are in [performance.md](performance.md).
