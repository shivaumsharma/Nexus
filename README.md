# Nexus

Nexus models an organization's applications, services, databases, cloud resources, and vendors (and, via the BHEL demo, physical supply chains: suppliers, raw materials, projects, customers) as a directed weighted graph, and answers four questions over it:

- **Graph queries** -- traversal, unweighted/weighted shortest path, max-flow/min-cut, cycle detection, topological order, connected components.
- **Cascading-failure simulation** -- if this node (or several at once) goes down, what else breaks, and in what order?
- **Risk analysis** -- which nodes are single points of failure, ranked by blast radius, optionally weighted by a real-world likelihood-of-disruption signal?
- **Mitigation recommendations** -- for each single point of failure, what's a concrete fix, and how much would it actually reduce risk?

The graph engine (`nexus.graph`, `nexus.algorithms`) is implemented from scratch on top of Python's standard library -- no graph libraries. It's exposed over a FastAPI + PostgreSQL backend with JWT auth and role-based access control. See [docs/architecture.md](docs/architecture.md) for the layering and [docs/graph-model.md](docs/graph-model.md) for the data model and algorithm complexity table.

## Quickstart (local, SQLite, zero external services)

```bash
python -m venv .venv
source .venv/Scripts/activate   # or .venv/bin/activate on macOS/Linux
pip install -e ".[dev]"

pytest                          # domain + API test suite (141 tests, all local)

uvicorn nexus.api.main:app --reload
# -> http://127.0.0.1:8000/docs
```

With no `DATABASE_URL` set, the app defaults to a local SQLite file (`dev.db`) and creates its own tables on startup -- nothing else to configure.

## Quickstart (PostgreSQL via Docker)

```bash
cp .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(32))"   # paste the output as JWT_SECRET_KEY in .env

docker compose up --build
# -> http://localhost:8000/docs
```

`docker-compose.yml` has no insecure default for `JWT_SECRET_KEY` -- it reads it from a `.env` file next to it and refuses to start without one, so that step isn't optional. This runs Postgres + the API together, applying Alembic migrations (`alembic upgrade head`) before starting `uvicorn`.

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
| `/graph` | node/edge CRUD, neighbors, BFS/DFS, shortest path (unweighted + Dijkstra-weighted), max-flow/min-cut, topological sort, cycle check, weak/strong connected components |
| `/simulation` | `POST /simulation/cascading-failure`, `POST /simulation/compound-failure` (multiple simultaneous failures) |
| `/analysis` | `GET /analysis/risk`, `GET /analysis/spof`, `GET /analysis/risk/weighted` |
| `/recommendation` | `GET /recommendation/mitigations` -- diversification candidates + projected risk reduction per single point of failure |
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

## Database migrations

```bash
alembic upgrade head                              # apply
alembic revision --autogenerate -m "description"  # generate a new one after changing models/
```

`alembic/env.py` reads `DATABASE_URL` from the same `Settings` the app uses, so migrations always target whatever database the app is currently configured for.

## Project layout

See [docs/architecture.md](docs/architecture.md) for the full picture; in short: `nexus.graph` / `nexus.algorithms` / `nexus.analysis` / `nexus.simulation` / `nexus.recommendation` are the framework-free domain layer, `nexus.models` / `nexus.db` / `nexus.repositories` are infrastructure, `nexus.services` is the application layer, and `nexus.api` is the FastAPI interface layer.

## License

[MIT](LICENSE)
