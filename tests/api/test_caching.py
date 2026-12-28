import asyncio

import pytest
from fakeredis import FakeAsyncRedis
from httpx import ASGITransport, AsyncClient
from redis.exceptions import ConnectionError as RedisConnectionError
from sqlalchemy.ext.asyncio import async_sessionmaker

from nexus.api.main import create_app
from nexus.core.cache import ResultCache
from nexus.core.config import get_settings
from nexus.db.session import build_engine, build_sessionmaker, get_db
from nexus.graph.edge import DependencyType, Edge
from nexus.graph.node import Node, NodeType
from nexus.models.base import Base
from nexus.repositories import graph_repository as repo
from nexus.services import simulation_service
from tests.api.conftest import auth_headers, register_and_login


@pytest.fixture
def redis() -> FakeAsyncRedis:
    return FakeAsyncRedis()


@pytest.fixture
async def user(app, client: AsyncClient, redis: FakeAsyncRedis) -> dict[str, str]:
    """An admin's headers, with a -> b -> c already in the graph and the cache on."""

    app.state.cache = ResultCache(redis)
    headers = auth_headers(await register_and_login(client, "admin"))
    for node_id in ("a", "b", "c"):
        await add_node(client, headers, node_id)
    for source, target in (("a", "b"), ("b", "c")):
        await add_edge(client, headers, source, target)
    return headers


async def add_node(client: AsyncClient, headers: dict[str, str], node_id: str) -> None:
    body = {"id": node_id, "name": node_id, "node_type": "service"}
    assert (await client.post("/graph/nodes", json=body, headers=headers)).status_code == 201


async def add_edge(client: AsyncClient, headers: dict[str, str], source: str, target: str) -> None:
    body = {"source_id": source, "target_id": target, "dependency_type": "uses"}
    assert (await client.post("/graph/edges", json=body, headers=headers)).status_code == 201


async def fail_node(client: AsyncClient, headers: dict[str, str], node_id: str = "c", **extra):
    return await client.post(
        "/simulation/cascading-failure",
        json={"failed_node_id": node_id, **extra},
        headers=headers,
    )


async def test_second_identical_query_is_a_hit_with_the_same_body(client, user) -> None:
    first, second = await fail_node(client, user), await fail_node(client, user)

    assert (first.headers["x-cache"], second.headers["x-cache"]) == ("miss", "hit")
    assert first.content == second.content
    assert second.headers["content-type"] == "application/json"


@pytest.mark.parametrize(
    ("method", "path", "body"),
    [
        ("POST", "/simulation/cascading-failure", {"failed_node_id": "c"}),
        ("POST", "/simulation/compound-failure", {"failed_node_ids": ["b", "c"]}),
        ("GET", "/analysis/risk", None),
        ("GET", "/analysis/spof?threshold=0", None),
        ("GET", "/analysis/risk/weighted", None),
        ("GET", "/recommendation/mitigations?threshold=0.6", None),
    ],
)
async def test_cached_answers_equal_uncached_ones(app, client, user, method, path, body) -> None:
    async def ask():
        return await client.request(method, path, json=body, headers=user)

    miss, hit = await ask(), await ask()
    app.state.cache = ResultCache(None)
    uncached = await ask()

    assert [r.headers["x-cache"] for r in (miss, hit, uncached)] == ["miss", "hit", "bypass"]
    assert miss.json() == hit.json() == uncached.json()


@pytest.mark.parametrize("change", ["add node", "delete node", "add edge", "delete edge", "import"])
async def test_every_kind_of_graph_change_invalidates(client, user, change) -> None:
    await fail_node(client, user)

    if change == "add node":
        await add_node(client, user, "d")
    elif change == "delete node":
        await client.delete("/graph/nodes/a", headers=user)
    elif change == "add edge":
        await add_edge(client, user, "a", "c")
    elif change == "delete edge":
        params = {"source_id": "a", "target_id": "b", "dependency_type": "uses"}
        await client.delete("/graph/edges", params=params, headers=user)
    else:
        nodes = [{"id": "z", "name": "z", "node_type": "service"}]
        await client.post("/graph/import", json={"nodes": nodes}, headers=user)

    after = await fail_node(client, user)
    assert after.headers["x-cache"] == "miss"
    if change.startswith("delete"):
        assert after.json()["total_impacted"] == 1


async def test_a_rejected_change_keeps_the_cache(client, user) -> None:
    await fail_node(client, user)

    duplicate = {"id": "a", "name": "a", "node_type": "service"}
    assert (await client.post("/graph/nodes", json=duplicate, headers=user)).status_code == 409
    assert (await client.delete("/graph/nodes/nope", headers=user)).status_code == 404

    assert (await fail_node(client, user)).headers["x-cache"] == "hit"


async def test_different_questions_do_not_share_an_answer(client, user) -> None:
    await fail_node(client, user)

    other_node = await fail_node(client, user, "b")
    filtered = await fail_node(client, user, dependency_types=["owned_by"])

    assert other_node.headers["x-cache"] == filtered.headers["x-cache"] == "miss"
    assert other_node.json()["total_impacted"] == 1
    assert filtered.json()["total_impacted"] == 0


async def test_dependency_type_order_does_not_matter(client, user) -> None:
    await fail_node(client, user, dependency_types=["uses", "owned_by"])
    again = await fail_node(client, user, dependency_types=["owned_by", "uses", "uses"])

    assert again.headers["x-cache"] == "hit"


async def test_errors_are_not_cached(client, user) -> None:
    assert (await fail_node(client, user, "d")).status_code == 404
    await add_node(client, user, "d")
    assert (await fail_node(client, user, "d")).status_code == 200


async def test_a_cached_answer_still_needs_a_login(client, user) -> None:
    await fail_node(client, user)
    assert (await fail_node(client, {})).status_code == 401


async def test_entries_expire(client, user, redis) -> None:
    await fail_node(client, user)
    [key] = await redis.keys("nexus:cache:*")
    assert 0 < await redis.ttl(key) <= 300


async def test_app_still_answers_when_redis_is_down(app, client, user) -> None:
    class DownRedis:
        calls = 0

        async def get(self, key):
            self.calls += 1
            raise RedisConnectionError("down")

    down = DownRedis()
    app.state.cache = ResultCache(down)  # type: ignore[arg-type]

    responses = [await fail_node(client, user) for _ in range(3)]

    assert [r.status_code for r in responses] == [200] * 3
    assert {r.headers["x-cache"] for r in responses} == {"bypass"}
    assert down.calls == 1  # not retried on every request


async def test_result_from_before_a_write_is_not_served_after_it(
    client, user, test_sessionmaker, monkeypatch
) -> None:
    """A write that lands while a query is still computing must not leave the old answer behind."""

    original = simulation_service.run_cascading_failure

    async def write_during_the_query(session, *args):
        report = await original(session, *args)
        monkeypatch.setattr(simulation_service, "run_cascading_failure", original)
        async with test_sessionmaker() as other:
            await repo.create_node(other, Node("late", "late", NodeType.SERVICE))
            await repo.create_edge(other, Edge("late", "c", DependencyType.USES))
            await other.commit()
        return report

    monkeypatch.setattr(simulation_service, "run_cascading_failure", write_during_the_query)

    assert (await fail_node(client, user)).json()["total_impacted"] == 2
    after = await fail_node(client, user)
    assert after.headers["x-cache"] == "miss"
    assert after.json()["total_impacted"] == 3


async def test_graph_is_read_once_per_version(client, user, monkeypatch) -> None:
    reads = 0
    original = repo._read_graph

    async def counting_read(session):
        nonlocal reads
        reads += 1
        return await original(session)

    monkeypatch.setattr(repo, "_read_graph", counting_read)
    await add_node(client, user, "d")
    await asyncio.gather(*(fail_node(client, user, node_id) for node_id in "abcd"))
    assert reads == 1

    await add_edge(client, user, "d", "c")
    assert (await fail_node(client, user)).json()["total_impacted"] == 3
    assert reads == 2


async def test_cache_setting_turns_the_kept_graph_off_too(client, user, monkeypatch) -> None:
    await fail_node(client, user)
    monkeypatch.setattr(get_settings(), "cache_enabled", False)
    monkeypatch.setattr(repo, "_latest_graph", ("not used", None))

    assert (await fail_node(client, user, "b")).json()["total_impacted"] == 1


async def test_concurrent_writes_and_reads_end_on_the_true_answer(tmp_path) -> None:
    """Uses a file database, so each request has its own connection as in production."""

    engine = build_engine(f"sqlite+aiosqlite:///{(tmp_path / 'graph.db').as_posix()}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    sessions: async_sessionmaker = build_sessionmaker(engine)

    async def override():
        async with sessions() as session:
            yield session

    app = create_app()
    app.dependency_overrides[get_db] = override
    app.state.cache = ResultCache(FakeAsyncRedis())
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        headers = auth_headers(await register_and_login(client, "admin"))
        await add_node(client, headers, "hub")

        async def write(i: int) -> None:
            await add_node(client, headers, f"n{i}")
            await add_edge(client, headers, f"n{i}", "hub")

        async def read() -> int:
            return (await fail_node(client, headers, "hub")).status_code

        results = await asyncio.gather(*(write(i) for i in range(5)), *(read() for _ in range(10)))
        final = await fail_node(client, headers, "hub")

    await engine.dispose()
    assert set(results[5:]) == {200}
    assert final.json()["total_impacted"] == 5
