import json

import httpx
import pytest

from nexus.core.config import get_settings
from nexus.services import import_service
from tests.api.conftest import auth_headers, register_and_login

NODES = [{"id": n, "name": n, "node_type": "service", "metadata": {"k": n}} for n in "ab"]
EDGE = {"source_id": "a", "target_id": "b", "dependency_type": "uses", "weight": 2.5}


@pytest.fixture
async def admin(client) -> dict[str, str]:
    return auth_headers(await register_and_login(client, "admin"))


@pytest.fixture
def validator(monkeypatch):
    """Point the app at a stand-in for the Go service and record what it is sent."""

    requests: list[dict] = []

    def use(reply) -> list[dict]:
        def handle(request: httpx.Request) -> httpx.Response:
            requests.append(json.loads(request.content))
            if isinstance(reply, Exception):
                raise reply
            return reply

        real_client = httpx.AsyncClient
        monkeypatch.setattr(get_settings(), "validator_url", "http://validator")
        monkeypatch.setattr(
            import_service.httpx,
            "AsyncClient",
            lambda **kw: real_client(transport=httpx.MockTransport(handle), **kw),
        )
        return requests

    return use


async def do_import(client, headers, nodes=NODES, edges=(EDGE,)):
    body = json.dumps({"nodes": nodes, "edges": list(edges)})
    return await client.post(
        "/graph/import", content=body, headers=headers | {"Content-Type": "application/json"}
    )


async def test_import_stores_nodes_and_edges(client, admin) -> None:
    response = await do_import(client, admin)

    assert response.status_code == 201
    assert response.json() == {"nodes_added": 2, "edges_added": 1}
    assert (await client.get("/graph/nodes", headers=admin)).json() == NODES
    assert (await client.get("/graph/edges", headers=admin)).json() == [EDGE]


async def test_importing_twice_conflicts_and_changes_nothing(client, admin) -> None:
    await do_import(client, admin)
    extra = {"id": "c", "name": "c", "node_type": "service"}
    response = await do_import(client, admin, nodes=[extra, *NODES])

    assert response.status_code == 409
    assert "2 node(s) already exist" in response.json()["detail"]
    assert len((await client.get("/graph/nodes", headers=admin)).json()) == 2


@pytest.mark.parametrize(
    ("nodes", "edges", "path"),
    [
        ([NODES[0], NODES[0]], [], "nodes[1]"),
        ([NODES[0] | {"node_type": "toaster"}], [], "nodes[0]"),
        ([NODES[0] | {"id": " "}], [], "nodes[0]"),
        ([NODES[0] | {"name": "x" * 256}], [], "nodes[0]"),
        ([NODES[0] | {"id": "a\x00"}], [], "nodes[0]"),
        (NODES, [EDGE, EDGE], "edges[1]"),
        (NODES, [EDGE | {"target_id": "ghost"}], "edges[0]"),
        (NODES, [EDGE | {"target_id": "a"}], "edges[0]"),
        (NODES, [EDGE | {"weight": 0}], "edges[0]"),
        (NODES, [EDGE | {"weight": float("nan")}], ""),
        (NODES, [EDGE | {"weight": float("inf")}], ""),
        ([NODES[0] | {"metadata": {"x": float("nan")}}], [], ""),
    ],
)
async def test_invalid_imports_store_nothing_even_without_the_validator(
    client, admin, nodes, edges, path
) -> None:
    response = await do_import(client, admin, nodes, edges)

    assert response.status_code == 422
    assert response.json()["problems"][0]["path"] == path
    assert (await client.get("/graph/nodes", headers=admin)).json() == []


async def test_empty_import_and_viewers_are_refused(client, admin) -> None:
    assert (await do_import(client, admin, nodes=[], edges=[])).status_code == 422
    viewer = auth_headers(await register_and_login(client, "viewer"))
    assert (await do_import(client, viewer)).status_code == 403


async def test_validator_is_asked_first(client, admin, validator) -> None:
    ok = {"valid": True, "problems": [], "total_problems": 0}
    sent = validator(httpx.Response(200, json=ok))

    assert (await do_import(client, admin)).status_code == 201
    assert sent[0]["edges"] == [EDGE]
    assert sent[0]["nodes"][0] == {"id": "a", "name": "a", "node_type": "service"}
    assert "service" in sent[0]["node_types"]
    assert "uses" in sent[0]["dependency_types"]


async def test_validator_problems_are_passed_on(client, admin, validator) -> None:
    problems = [{"path": "nodes[0].id", "message": "m1"}, {"path": "edges[0]", "message": "m2"}]
    validator(httpx.Response(200, json={"valid": False, "problems": problems, "total_problems": 7}))
    response = await do_import(client, admin)

    assert response.status_code == 422
    assert response.json() == {"detail": "The import has 7 problem(s).", "problems": problems}


@pytest.mark.parametrize(
    "reply",
    [
        httpx.ConnectError("down"),
        httpx.ReadTimeout("slow"),
        httpx.Response(500),
        httpx.Response(200, text="not json"),
        httpx.Response(200, json=[]),
        httpx.Response(200, json={}),
    ],
    ids=["down", "slow", "500", "not json", "list", "empty"],
)
async def test_broken_validator_stops_the_import(client, admin, validator, reply) -> None:
    validator(reply)

    assert (await do_import(client, admin)).status_code == 503
    assert (await client.get("/graph/nodes", headers=admin)).json() == []
