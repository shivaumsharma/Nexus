# Nexus

Shows what else breaks when one system, supplier or vendor fails, and what to fix first. It models a company's applications, services, vendors and supply chains as a graph, then simulates failures and ranks the weak points.

**[Open the live demo](https://nexus-bhel-demo.onrender.com)** (free hosting, so the first load can take a minute). It started as my internship project at BHEL.

## What it does

- **Simulates failures:** pick one or more parts to go down, and it shows everything that breaks after them, in order.
- **Finds single points of failure:** the parts that would take the most down with them, ranked.
- **Suggests fixes:** for each weak point, a concrete change and how much it would lower the risk.
- **Answers graph questions:** shortest paths, maximum flow, cycles and connected groups.

## Key results

- I wrote every graph algorithm myself instead of using a library: BFS, DFS, Dijkstra, max-flow and min-cut, cycle detection, topological sort and Tarjan's strongly connected components.
- A faster duplicate-edge check builds a 10,000-node, 50,000-edge graph in 0.09s, against 40.8s for a scan-everything version I rebuilt for the test. The gap grows with graph size.
- Caching makes repeated failure queries faster. With 20 users at once, the p95 response time drops from over 2.6 seconds to under 0.2 seconds. One API process goes from about 15 to over 200 requests per second.
- The cache is never out of date after a change. Every change to the graph gives it a new version, and old answers stop being used.
- Long simulations run in the background. Four processes finish 10,000 simulations 3.4 times faster than one.
- 230 automated tests run locally with no outside services. The Go service has its own tests.

The [performance notes](docs/performance.md) explain how I measured these.

## Built with

| Part | Built with |
|---|---|
| Graph engine | Python standard library only |
| API | FastAPI, JWT login with three roles (viewer, analyst, admin) |
| Database | PostgreSQL or SQLite, SQLAlchemy 2.0, Alembic migrations |
| Cache and job queue | Redis, arq |
| Import checks | A small Go service, standard library only |
| Monitoring | JSON logs, Prometheus, Grafana |
| Load testing | k6 |
| Running it | Docker Compose, GitHub Actions |

## Run it

```bash
python -m venv .venv && source .venv/bin/activate   # on Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest                                              # 230 tests
python scripts/serve_demo.py                        # the BHEL demo at http://localhost:8000/demo
```

To run the full API instead, use `uvicorn nexus.api.main:app --reload` and open http://127.0.0.1:8000/docs.

To start everything with Docker (API, worker, Postgres, Redis, Go service, Prometheus and Grafana), put a `JWT_SECRET_KEY` in `.env` as shown in `.env.example`, then run:

```bash
docker compose up --build
```

The API is at http://localhost:8000 and the Grafana dashboard is at http://localhost:3000.

## More detail

- [Full guide](docs/DETAILS.md): Docker setup, roles and login, every API endpoint, the synthetic dataset, benchmarks and migrations.
- [Performance](docs/performance.md): load test and benchmark results, and how to run them.
- [Architecture](docs/architecture.md) and [graph model](docs/graph-model.md): how the code is layered and how fast each algorithm is.

Built by Shivaum Shekhar Sharma. Assisted by Claude. [MIT licence](LICENSE).
