# Performance

All numbers below were measured on 28 December 2026 on one Windows 11 laptop with 20 logical CPUs. The load test ran the whole Docker Compose stack, with k6 on the same machine and other containers idling. Absolute times will differ on other machines, so compare the rows with each other.

## Load test: before and after caching

The test loads a graph of 750 nodes and 3,500 edges. Users then keep asking what breaks if one of 50 popular nodes fails (`POST /simulation/cascading-failure`), with no pause between requests. Each run lasts 12 seconds against one API process. The Redis cache is emptied before each 20-user run.

| Case | Cache | p50 | p95 | p99 | Requests per second |
| --- | --- | --- | --- | --- | --- |
| 1 user | off | 99.7 ms | 245.9 ms | 270.1 ms | 9 |
| 1 user | on | 3.8 ms | 5.5 ms | 6.4 ms | 240 |
| 20 users | off | 1,271 ms | 2,621 ms | 3,891 ms | 15 |
| 20 users | on | 59.8 ms | 96.4 ms | 166.3 ms | 303 |
| 20 users, graph changes every 2 s | off | 995 ms | 3,233 ms | 4,636 ms | 16 |
| 20 users, graph changes every 2 s | on | 67.0 ms | 169.1 ms | 226.6 ms | 248 |

No request failed. An earlier round gave the same picture with some noise:

| Case | Cache | p50 | p95 | p99 | Requests per second |
| --- | --- | --- | --- | --- | --- |
| 1 user | off | 50.4 ms | 105.4 ms | 121.2 ms | 15 |
| 1 user | on | 4.7 ms | 12.2 ms | 21.2 ms | 164 |
| 20 users | off | 953 ms | 3,314 ms | 5,519 ms | 16 |
| 20 users | on | 83.3 ms | 189.7 ms | 318.8 ms | 202 |
| 20 users, graph changes every 2 s | on | 66.9 ms | 153.5 ms | 210.5 ms | 254 |

How to read this:

- With the cache off, one API process can answer about 15 of these requests per second. Twenty users who never pause send more than that, so most of their wait is time in line.
- The test asks about few distinct nodes, which suits a cache. Traffic that never repeats a question gains only from the graph kept in memory (see below).

### What the test changed

The first version cached only finished answers in Redis. When the graph changed every 2 seconds it barely helped: 20 requests per second against 16 with the cache off, and a p50 of 1,087 ms. Every change made all 50 answers stale, and each new answer loaded the whole graph from Postgres again. Loading takes far longer than the simulation itself. The API now also keeps the last loaded graph in memory and reloads it only after a change. That took the same case to about 250 requests per second.

### Run it

```bash
docker compose up --build -d --wait
docker compose run --rm k6                                        # 20 users
docker compose run --rm -e USERS=1 k6                             # 1 user
docker compose run --rm -e WRITE_EVERY=2 k6                       # with graph changes

CACHE_ENABLED=false docker compose up -d --wait api               # the same with caching off
docker compose run --rm k6
```

Use an empty database. The test registers its own user, and only the first user of a new database may import a graph. `docker compose down -v` deletes the database and starts over.

## Parallel simulations

A failure sweep runs one simulation per node or per pair of nodes. They do not depend on each other, so the worker spreads them over several processes. Threads would not help, because the simulation is pure Python and holds the interpreter lock.

10,000 pair failures on 750 nodes and 3,500 edges, best of three runs, including the time to start the processes:

| Processes | Seconds | Speedup |
| --- | --- | --- |
| 1 | 10.46 | 1.0x |
| 2 | 6.31 | 1.7x |
| 4 | 3.11 | 3.4x |
| 8 | 2.71 | 3.9x |

Going from 4 to 8 adds little here, so the worker uses 4 by default (`SIMULATION_WORKERS`). The benchmark also checks that every run gives the same results as the single process.

```bash
python benchmarks/bench_parallel.py
```

While the worker ran a sweep of 19,900 pairs, the median time of a cached API request went from 5.5 ms to 6.3 ms.
