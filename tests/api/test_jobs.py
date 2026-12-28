import asyncio

import pytest
from arq.worker import Worker, func
from fakeredis import FakeAsyncRedis
from redis.exceptions import ConnectionError as RedisConnectionError

from nexus.core.config import get_settings
from nexus.graph.exceptions import NodeNotFoundError
from nexus.jobs.queue import QUEUE_NAME, SWEEP_JOB, build_redis, deserialize, serialize
from nexus.jobs.tasks import failure_sweep
from tests.api.conftest import auth_headers, register_and_login


@pytest.fixture
def queue(app):
    app.state.redis = build_redis(FakeAsyncRedis().connection_pool)
    return app.state.redis


@pytest.fixture
async def user(client) -> dict[str, str]:
    """An admin's headers, with a -> b -> c in the graph."""

    headers = auth_headers(await register_and_login(client, "admin"))
    nodes = [{"id": n, "name": n, "node_type": "service"} for n in "abc"]
    edges = [
        {"source_id": s, "target_id": t, "dependency_type": "uses"} for s, t in ("ab", "bc")
    ]
    body = {"nodes": nodes, "edges": edges}
    assert (await client.post("/graph/import", json=body, headers=headers)).status_code == 201
    return headers


@pytest.fixture
def run_worker(queue, test_sessionmaker):
    async def run(function=failure_sweep, **options) -> None:
        worker = Worker(
            [func(function, name=SWEEP_JOB)],
            queue_name=QUEUE_NAME,
            redis_pool=queue,
            ctx={"sessionmaker": test_sessionmaker},
            burst=True,
            poll_delay=0.01,
            handle_signals=False,
            job_serializer=serialize,
            job_deserializer=deserialize,
            **options,
        )
        await asyncio.wait_for(worker.async_run(), 20)

    return run


async def submit(client, headers, **body) -> str:
    response = await client.post("/jobs/failure-sweep", json=body, headers=headers)
    assert response.status_code == 202, response.text
    assert response.headers["location"] == response.json()["status_url"]
    return response.json()["status_url"]


async def test_sweep_goes_from_queued_to_finished(client, user, run_worker) -> None:
    url = await submit(client, user)
    waiting = (await client.get(url, headers=user)).json()
    await run_worker()
    done = (await client.get(url, headers=user)).json()

    assert waiting["status"] == "queued"
    assert waiting["result"] is None
    assert done["status"] == "finished"
    assert done["queued_at"] <= done["started_at"] <= done["finished_at"]
    assert done["result"] == {
        "scenarios_run": 3,
        "worst": [
            {"failed_node_ids": ["c"], "total_impacted": 2, "max_depth": 2},
            {"failed_node_ids": ["b"], "total_impacted": 1, "max_depth": 1},
            {"failed_node_ids": ["a"], "total_impacted": 0, "max_depth": 0},
        ],
    }


async def test_pairs_of_chosen_nodes(client, user, run_worker) -> None:
    url = await submit(client, user, node_ids=["a", "c", "a"], failures_at_once=2, top=1)
    await run_worker()

    assert (await client.get(url, headers=user)).json()["result"] == {
        "scenarios_run": 1,
        "worst": [{"failed_node_ids": ["a", "c"], "total_impacted": 1, "max_depth": 1}],
    }


async def test_dependency_types_reach_the_simulation(client, user, run_worker) -> None:
    url = await submit(client, user, dependency_types=["owned_by"])
    await run_worker()

    worst = (await client.get(url, headers=user)).json()["result"]["worst"]
    assert {scenario["total_impacted"] for scenario in worst} == {0}


async def test_running_job_reports_running_and_a_slow_one_times_out(
    client, user, run_worker
) -> None:
    started = asyncio.Event()

    async def slow_job(ctx, **kwargs):
        started.set()
        await asyncio.sleep(60)

    url = await submit(client, user)
    worker = asyncio.create_task(run_worker(slow_job, job_timeout=0.3))
    await asyncio.wait_for(started.wait(), 10)
    running = (await client.get(url, headers=user)).json()
    await worker
    stopped = (await client.get(url, headers=user)).json()

    assert running["status"] == "running"
    assert (stopped["status"], stopped["error"]) == (
        "failed",
        "The job took too long and was stopped.",
    )


@pytest.mark.parametrize(
    ("error", "shown"),
    [
        (NodeNotFoundError("Node 'c' does not exist."), "Node 'c' does not exist."),
        (
            RuntimeError("postgres://user:hunter2@db"),
            "The job failed unexpectedly. See the worker log.",
        ),
    ],
)
async def test_failed_job_shows_a_safe_error(client, user, run_worker, error, shown) -> None:
    async def broken_job(ctx, **kwargs):
        raise error

    url = await submit(client, user)
    await run_worker(broken_job)

    body = (await client.get(url, headers=user)).json()
    assert (body["status"], body["error"], body["result"]) == ("failed", shown, None)


async def test_node_deleted_while_the_job_waits(client, user, run_worker) -> None:
    url = await submit(client, user, node_ids=["a", "c"])
    await client.delete("/graph/nodes/c", headers=user)
    await run_worker()

    assert (await client.get(url, headers=user)).json()["error"] == "Node 'c' does not exist."


@pytest.mark.parametrize(
    ("body", "code"),
    [
        ({"node_ids": ["ghost"]}, 404),
        ({"node_ids": []}, 422),
        ({"node_ids": ["a"], "failures_at_once": 2}, 422),
        ({"failures_at_once": 3}, 422),
        ({"top": 0}, 422),
        ({"dependency_types": ["likes"]}, 422),
    ],
)
async def test_bad_requests_are_refused_up_front(client, user, queue, body, code) -> None:
    response = await client.post("/jobs/failure-sweep", json=body, headers=user)
    assert response.status_code == code
    assert await queue.zcard(QUEUE_NAME) == 0


async def test_empty_graph_and_oversized_sweeps_are_refused(
    client, user, queue, monkeypatch
) -> None:
    monkeypatch.setattr(get_settings(), "max_sweep_scenarios", 2)
    too_many = await client.post("/jobs/failure-sweep", json={}, headers=user)
    for node_id in "abc":
        await client.delete(f"/graph/nodes/{node_id}", headers=user)
    empty = await client.post("/jobs/failure-sweep", json={}, headers=user)

    assert (too_many.status_code, empty.status_code) == (422, 422)


async def test_full_queue_is_refused(client, user, queue, monkeypatch) -> None:
    monkeypatch.setattr(get_settings(), "max_queued_jobs", 1)
    await submit(client, user)
    response = await client.post("/jobs/failure-sweep", json={}, headers=user)

    assert response.status_code == 429
    assert "retry-after" in response.headers


async def test_unknown_job_is_404_and_login_is_required(client, user, queue) -> None:
    assert (await client.get("/jobs/nope", headers=user)).status_code == 404
    assert (await client.get("/jobs/nope")).status_code == 401
    assert (await client.post("/jobs/failure-sweep", json={})).status_code == 401


async def test_without_redis_jobs_say_so(app, client, user) -> None:
    assert (await client.get("/jobs/x", headers=user)).status_code == 503

    class DownRedis:
        async def zcard(self, name):
            raise RedisConnectionError("down")

    app.state.redis = DownRedis()
    response = await client.post("/jobs/failure-sweep", json={}, headers=user)
    assert response.status_code == 503
