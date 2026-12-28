import json
import logging

import pytest
from fakeredis import FakeAsyncRedis
from prometheus_client import REGISTRY

from nexus.core.cache import ResultCache
from nexus.core.log_config import JsonFormatter, request_id_var
from tests.api.conftest import auth_headers, register_and_login


def request_count(method: str, route: str, status: str) -> float:
    labels = {"method": method, "route": route, "status": status}
    return REGISTRY.get_sample_value("nexus_http_request_duration_seconds_count", labels) or 0


async def test_requests_are_counted_by_route_template_not_by_path(client) -> None:
    headers = auth_headers(await register_and_login(client, "admin"))
    before = request_count("GET", "/graph/nodes/{node_id}", "404")

    for node_id in ("one", "two"):
        await client.get(f"/graph/nodes/{node_id}", headers=headers)

    assert request_count("GET", "/graph/nodes/{node_id}", "404") == before + 2


async def test_unknown_paths_and_methods_share_one_series(client) -> None:
    before = request_count("GET", "unmatched", "404")
    await client.get("/no/such/page")
    await client.get("/another/one")
    await client.request("MADEUP", "/x")

    assert request_count("GET", "unmatched", "404") == before + 2
    assert request_count("other", "unmatched", "404") >= 1


async def test_metrics_page_has_latency_cache_and_queue(app, client) -> None:
    app.state.redis = FakeAsyncRedis()
    app.state.cache = ResultCache(app.state.redis)
    await app.state.redis.zadd("nexus:jobs", {"one": 1, "two": 2})
    headers = auth_headers(await register_and_login(client, "admin"))
    node = {"id": "a", "name": "a", "node_type": "service"}
    await client.post("/graph/nodes", json=node, headers=headers)
    for _ in range(2):
        await client.get("/analysis/risk", headers=headers)

    response = await client.get("/metrics")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("text/plain")
    assert "nexus_http_request_duration_seconds_bucket" in response.text
    assert 'nexus_cache_requests_total{query="risk",result="hit"}' in response.text
    assert "nexus_job_queue_depth 2.0" in response.text
    assert "nexus_redis_up 1.0" in response.text


async def test_metrics_page_works_without_redis(client) -> None:
    response = await client.get("/metrics")

    assert response.status_code == 200
    assert "nexus_redis_up 0.0" in response.text
    assert "nexus_job_queue_depth NaN" in response.text


async def test_each_request_is_logged_with_its_id(client, caplog) -> None:
    caplog.set_level(logging.INFO, logger="nexus.request")

    response = await client.get("/no/such/page?token=secret", headers={"X-Request-ID": "abc-123"})

    [record] = [r for r in caplog.records if r.name == "nexus.request"]
    assert response.headers["x-request-id"] == "abc-123"
    assert (record.method, record.path, record.status) == ("GET", "/no/such/page", 404)
    assert record.duration_ms >= 0
    assert "secret" not in json.dumps(record.__dict__, default=str)


@pytest.mark.parametrize("bad_id", ["", "a b", 'x"}{', "a" * 65])
async def test_unsafe_request_ids_are_replaced(client, bad_id) -> None:
    response = await client.get("/health", headers={"X-Request-ID": bad_id})
    assert response.headers["x-request-id"] != bad_id
    assert len(response.headers["x-request-id"]) == 32


async def test_crashes_are_counted_and_logged(app, client, caplog) -> None:
    @app.get("/boom")
    async def boom() -> None:
        raise RuntimeError("boom")

    before = request_count("GET", "/boom", "500")
    with pytest.raises(RuntimeError):
        await client.get("/boom")

    assert request_count("GET", "/boom", "500") == before + 1
    assert any(r.exc_info for r in caplog.records if r.name == "nexus.request")


def test_log_lines_are_single_json_objects() -> None:
    record = logging.LogRecord("x", logging.INFO, "f", 1, "line %s", ("one\ntwo",), None)
    record.status = 200
    token = request_id_var.set("rid")
    try:
        line = JsonFormatter().format(record)
    finally:
        request_id_var.reset(token)

    assert "\n" not in line
    entry = json.loads(line)
    assert entry.pop("time").endswith("+00:00")
    assert entry == {
        "level": "info",
        "logger": "x",
        "message": "line one\ntwo",
        "request_id": "rid",
        "status": 200,
    }
