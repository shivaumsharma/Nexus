# Nexus

Nexus models an organization's applications, services, databases, cloud resources, and vendors (and, via the BHEL demo, physical supply chains: suppliers, raw materials, projects, customers) as a directed weighted graph, and answers four questions over it:

- **Graph queries** -- traversal, unweighted/weighted shortest path, max-flow/min-cut, cycle detection, topological order, connected components.
- **Cascading-failure simulation** -- if this node (or several at once) goes down, what else breaks, and in what order?
- **Risk analysis** -- which nodes are single points of failure, ranked by blast radius, optionally weighted by a real-world likelihood-of-disruption signal?
- **Mitigation recommendations** -- for each single point of failure, what's a concrete fix, and how much would it actually reduce risk?

The graph engine (`nexus.graph`, `nexus.algorithms`) is implemented from scratch on top of Python's standard library -- no graph libraries. It's exposed over a FastAPI + PostgreSQL backend with JWT auth and role-based access control. See [docs/architecture.md](architecture.md) for the layering and [docs/graph-model.md](graph-model.md) for the data model and algorithm complexity table.

## Quickstart (local, SQLite, zero external services)

```bash
python -m venv .venv
source .venv/Scripts/activate   # or .venv/bin/activate on macOS/Linux
pip install -e ".[dev]"

pytest                          # domain + API test suite (234 tests, all local)

uvicorn nexus.api.main:app --reload
# -> http://127.0.0.1:8000/docs
```

With no `DATABASE_URL` set, the app defaults to a local SQLite file (`dev.db`) and creates its own tables on startup -- nothing else to configure.

## Run the BHEL demo

```bash
python scripts/serve_demo.py    # -> http://localhost:8000/demo
```

This starts from an empty SQLite database, loads the demo data, then opens the server. It needs no settings, and visitors can only read the graph. The data is rebuilt on every start, so use it for demos only.

## Quickstart (PostgreSQL via Docker)

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(32))"   # paste the output as JWT_SECRET_KEY in .env

docker compose up --build
# -> http://localhost:8000/docs
```

`docker-compose.yml` has no insecure default for `JWT_SECRET_KEY` -- it reads it from a `.env` file next to it and refuses to start without one, so that step isn't optional. This starts everything together, applying Alembic migrations (`alembic upgrade head`) before starting `uvicorn`:

| Service | What it does | Address |
| --- | --- | --- |
| `api` | The FastAPI app | http://localhost:8000 |
| `worker` | Runs background jobs (`python -m nexus.jobs`) | |
| `db` | PostgreSQL | localhost:5432 |
| `redis` | Result cache and job queue, in memory only | |
| `import-validator` | Go service that checks graph imports | |
| `prometheus` | Collects metrics | http://localhost:9090 |
| `grafana` | Dashboard, no login, this machine only | http://localhost:3000 |

If a port is taken, set `API_PORT` or `DB_PORT`.

## Caching

Set `REDIS_URL` to turn on the result cache. Simulation, analysis and recommendation answers are then stored for 5 minutes (`CACHE_TTL_SECONDS`). The `X-Cache` response header says `hit`, `miss` or `bypass`.

Every graph change writes a new random version to the `graph_state` table in the same transaction. The version is part of each cache key, so an answer from before a change can't be served after it, even if Redis was down when the change happened. If Redis fails, the API computes answers itself and tries Redis again after 5 seconds.

The API also keeps the last loaded graph in memory for as long as its version is current. `CACHE_ENABLED=false` turns both off.

If you change the graph with SQL instead of the API, also change the version: `UPDATE graph_state SET version = md5(random()::text)`.

## Background jobs

A failure sweep fails every node, or every pair of nodes, and returns the worst cases. It can take minutes, so it runs in the worker:

```bash
curl -X POST localhost:8000/jobs/failure-sweep -H "Authorization: Bearer $TOKEN" \
  -H 'Content-Type: application/json' -d '{"failures_at_once": 2, "node_ids": ["a", "b", "c"], "top": 10}'
# -> 202 {"job_id": "...", "status_url": "/jobs/...", "scenarios": 3}

curl localhost:8000/jobs/<job_id> -H "Authorization: Bearer $TOKEN"
# -> {"status": "queued" | "running" | "finished" | "failed", "result": ..., "error": ...}
```

Leave out `node_ids` to cover the whole graph. Results are kept for an hour. A job stops after 10 minutes, a sweep may have at most 300,000 scenarios, and at most 50 jobs may wait. All of these are settings in `nexus/core/config.py`. If the worker restarts in the middle of a job, the job starts again. If Redis restarts, waiting jobs and results are lost. Without `REDIS_URL` these endpoints return 503.

## Logs and metrics

The API and the worker write one JSON object per line to stderr. Each request gets an id, returned as `X-Request-ID` and added to its log lines.

`GET /metrics` serves Prometheus metrics: request latency by route, cache hits and misses, jobs in the queue, and whether Redis is up. It has no login, so keep it on a private network or set `METRICS_ENABLED=false`. The public demo turns it off. The Grafana dashboard is in `deploy/grafana/dashboards/nexus.json`.

## Importing a graph

`POST /graph/import` adds many nodes and edges at once, all or nothing. It takes the format that the dataset generator exports. When `VALIDATOR_URL` is set, the Go service in `services/import-validator` checks the import first and lists every problem with its position. Without it, the app reports only the first problem. Run the Go tests with `go test ./...` in that folder.

## Auth & RBAC

Three roles: `viewer` (read graph/analysis/simulation), `analyst` (+ create/update/delete nodes and edges), `admin` (+ promote other users' roles). Self-service registration (`POST /auth/register`) always starts a user at `viewer` -- **except** the very first user ever registered against a fresh database, which is bootstrapped as `admin` so there's someone able to promote anyone else via `PATCH /auth/users/{username}/role`.

```bash
curl -X POST localhost:8000/auth/register -H 'Content-Type: application/json' \
  -d '{"username": "alice", "password": "hunter22"}'

curl -X POST localhost:8000/auth/login -d 'username=alice&password=hunter22'
# -> {"access_token": "...", "token_type": "bearer"}
```

## API surface

| Router | Endpoints |
| --- | --- |
| `/auth` | register, login (JWT), `/me`, promote a user's role (admin) |
| `/graph` | node/edge CRUD, bulk import, neighbors, BFS/DFS, shortest path (unweighted + Dijkstra-weighted), max-flow/min-cut, topological sort, cycle check, weak/strong connected components |
| `/simulation` | `POST /simulation/cascading-failure`, `POST /simulation/compound-failure` (multiple simultaneous failures) |
| `/analysis` | `GET /analysis/risk`, `GET /analysis/spof`, `GET /analysis/risk/weighted` |
| `/recommendation` | `GET /recommendation/mitigations` -- diversification candidates + projected risk reduction per single point of failure |
| `/jobs` | `POST /jobs/failure-sweep`, `GET /jobs/{job_id}` |
| `/metrics` | Prometheus metrics |
| `/news` | `GET /news` -- proxies NewsAPI for the BHEL demo's live "latest & trending" panel |

## Synthetic dataset

Generates a realistic random graph (default 750 nodes / 3,500 edges, within the 500-1,000 node / 2,000-5,000 edge range) across every `NodeType`/`DependencyType`:

```bash
python -m nexus.utils.dataset_generator --nodes 750 --edges 3500 --seed 42 \
  --export data/synthetic/synthetic_graph.json

# or seed it straight into whatever DATABASE_URL points at:
python -m nexus.utils.dataset_generator --nodes 750 --edges 3500 --seed-db
```

## Benchmarks

Stdlib-only benchmarking suite (`time.perf_counter` + `tracemalloc`, no external benchmarking library) measuring construction, traversal, and memory across a size ladder up to 10,000 nodes / 50,000 edges:

```bash
python benchmarks/run_benchmarks.py --max-nodes 10000 --max-edges 50000
python benchmarks/run_benchmarks.py --quick   # fast sanity check
```

Writes a Markdown report to `benchmarks/results.md`.

### Why `add_edge` only checks the source node's own edges

`Graph.add_edge` rejects duplicate edges by scanning only the source node's outgoing edges, which is O(out-degree). Scanning every edge in the graph instead would be O(E) per insertion, so O(E²) to build a graph. `benchmarks/bench_add_edge.py` measures the difference on generated graphs (same seed for both variants):

```bash
python benchmarks/bench_add_edge.py            # up to 5,000 nodes / 25,000 edges (about 15 s)
python benchmarks/bench_add_edge.py --full     # also 10,000 nodes / 50,000 edges (the baseline takes about 40 s)
```

| Nodes | Edges | Full-scan baseline (s) | Current `add_edge` (s) | Ratio |
| --- | --- | --- | --- | --- |
| 500 | 2,500 | 0.088 | 0.0034 | 26x |
| 1,000 | 5,000 | 0.350 | 0.0073 | 48x |
| 2,500 | 12,500 | 2.225 | 0.0180 | 123x |
| 5,000 | 25,000 | 9.379 | 0.0403 | 233x |
| 10,000 | 50,000 | 40.759 | 0.0937 | 435x |

Python 3.13.7 on Windows (AMD64); single run of the baseline, best of three for the current code. Treat the ratio as indicative: it grows with graph size, as an O(E²) versus O(E) comparison should, and it will differ on other machines.

**What this does and does not show.** The baseline is a reconstruction written for this benchmark (a `Graph` subclass whose duplicate check scans every edge), not a copy of any earlier version of the code and not a third-party graph library. It isolates one change, the duplicate check; everything else is identical. It does not support any claim about other parts of the engine.

## Database migrations

```bash
alembic upgrade head                              # apply
alembic revision --autogenerate -m "description"  # generate a new one after changing models/
```

`alembic/env.py` reads `DATABASE_URL` from the same `Settings` the app uses, so migrations always target whatever database the app is currently configured for.

## Project layout

See [docs/architecture.md](architecture.md) for the full picture; in short: `nexus.graph` / `nexus.algorithms` / `nexus.analysis` / `nexus.simulation` / `nexus.recommendation` are the framework-free domain layer, `nexus.models` / `nexus.db` / `nexus.repositories` are infrastructure, `nexus.services` is the application layer, and `nexus.api` is the FastAPI interface layer.

Assisted by Claude.

## License

[MIT](../LICENSE)
