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
- 143 automated tests run locally with no outside services.

## Built with

| Part | Built with |
|---|---|
| Graph engine | Python standard library only |
| API | FastAPI, JWT login with three roles (viewer, analyst, admin) |
| Database | PostgreSQL or SQLite, SQLAlchemy 2.0, Alembic migrations |
| Running it | Docker, GitHub Actions |

## Run it

```bash
python -m venv .venv && source .venv/bin/activate   # on Windows: .venv\Scripts\activate
pip install -e ".[dev]"
pytest                                              # 143 tests
python scripts/serve_demo.py                        # the BHEL demo at http://localhost:8000/demo
```

To run the full API instead, use `uvicorn nexus.api.main:app --reload` and open http://127.0.0.1:8000/docs.

## More detail

- [Full guide](docs/DETAILS.md): Docker setup, roles and login, every API endpoint, the synthetic dataset, benchmarks and migrations.
- [Architecture](docs/architecture.md) and [graph model](docs/graph-model.md): how the code is layered and how fast each algorithm is.

Built by Shivaum Shekhar Sharma. Assisted by Claude. [MIT licence](LICENSE).
