import pytest
from httpx import AsyncClient

from tests.api.conftest import auth_headers, register_and_login


async def _seed_chain_graph(client: AsyncClient, token: str) -> None:
    """a --depends_on--> b --depends_on--> c"""

    headers = auth_headers(token)
    for node_id in ("a", "b", "c"):
        response = await client.post(
            "/graph/nodes",
            json={"id": node_id, "name": node_id, "node_type": "service", "metadata": {}},
            headers=headers,
        )
        assert response.status_code == 201

    for source, target in (("a", "b"), ("b", "c")):
        response = await client.post(
            "/graph/edges",
            json={
                "source_id": source,
                "target_id": target,
                "dependency_type": "depends_on",
                "weight": 1.0,
            },
            headers=headers,
        )
        assert response.status_code == 201


async def test_analyst_can_create_node_but_viewer_cannot(client: AsyncClient) -> None:
    admin_token = await register_and_login(client, "graph-admin")
    viewer_token = await register_and_login(client, "graph-viewer")

    ok = await client.post(
        "/graph/nodes",
        json={"id": "svc-a", "name": "Service A", "node_type": "service", "metadata": {}},
        headers=auth_headers(admin_token),
    )
    assert ok.status_code == 201

    forbidden = await client.post(
        "/graph/nodes",
        json={"id": "svc-b", "name": "Service B", "node_type": "service", "metadata": {}},
        headers=auth_headers(viewer_token),
    )
    assert forbidden.status_code == 403


async def test_duplicate_node_returns_409(client: AsyncClient) -> None:
    token = await register_and_login(client, "dup-node-admin")
    payload = {"id": "svc-x", "name": "Service X", "node_type": "service", "metadata": {}}

    first = await client.post("/graph/nodes", json=payload, headers=auth_headers(token))
    second = await client.post("/graph/nodes", json=payload, headers=auth_headers(token))

    assert first.status_code == 201
    assert second.status_code == 409


async def test_get_unknown_node_returns_404(client: AsyncClient) -> None:
    token = await register_and_login(client, "notfound-admin")

    response = await client.get("/graph/nodes/unknown", headers=auth_headers(token))

    assert response.status_code == 404


async def test_edge_requires_existing_endpoints(client: AsyncClient) -> None:
    token = await register_and_login(client, "edge-admin")
    headers = auth_headers(token)
    await client.post(
        "/graph/nodes",
        json={"id": "only-node", "name": "Only Node", "node_type": "service", "metadata": {}},
        headers=headers,
    )

    response = await client.post(
        "/graph/edges",
        json={
            "source_id": "only-node",
            "target_id": "missing-node",
            "dependency_type": "depends_on",
        },
        headers=headers,
    )

    assert response.status_code == 404


async def test_bfs_and_dfs_traversal(client: AsyncClient) -> None:
    token = await register_and_login(client, "traverse-admin")
    await _seed_chain_graph(client, token)
    headers = auth_headers(token)

    bfs = await client.get("/graph/traverse/bfs", params={"start_id": "a"}, headers=headers)
    assert bfs.status_code == 200
    assert bfs.json()["node_ids"] == ["a", "b", "c"]

    dfs = await client.get("/graph/traverse/dfs", params={"start_id": "a"}, headers=headers)
    assert dfs.status_code == 200
    assert dfs.json()["node_ids"] == ["a", "b", "c"]


async def test_shortest_path_returns_404_when_unreachable(client: AsyncClient) -> None:
    token = await register_and_login(client, "path-admin")
    headers = auth_headers(token)
    for node_id in ("x", "y"):
        await client.post(
            "/graph/nodes",
            json={"id": node_id, "name": node_id, "node_type": "service", "metadata": {}},
            headers=headers,
        )

    response = await client.get(
        "/graph/traverse/shortest-path",
        params={"start_id": "x", "target_id": "y"},
        headers=headers,
    )

    assert response.status_code == 404


async def test_topological_sort_and_cycle_detection(client: AsyncClient) -> None:
    token = await register_and_login(client, "topo-admin")
    await _seed_chain_graph(client, token)
    headers = auth_headers(token)

    topo = await client.get("/graph/topological-sort", headers=headers)
    assert topo.status_code == 200
    assert topo.json()["node_ids"] == ["a", "b", "c"]

    cycle = await client.get("/graph/cycle", headers=headers)
    assert cycle.status_code == 200
    assert cycle.json()["has_cycle"] is False

    await client.post(
        "/graph/edges",
        json={"source_id": "c", "target_id": "a", "dependency_type": "uses"},
        headers=headers,
    )

    cycle_after = await client.get("/graph/cycle", headers=headers)
    assert cycle_after.json()["has_cycle"] is True


async def test_connected_components(client: AsyncClient) -> None:
    token = await register_and_login(client, "components-admin")
    await _seed_chain_graph(client, token)
    headers = auth_headers(token)

    weak = await client.get("/graph/components/weak", headers=headers)
    assert weak.status_code == 200
    assert weak.json()["components"] == [["a", "b", "c"]]

    strong = await client.get("/graph/components/strong", headers=headers)
    assert strong.status_code == 200
    assert {frozenset(c) for c in strong.json()["components"]} == {
        frozenset(["a"]),
        frozenset(["b"]),
        frozenset(["c"]),
    }


async def test_weighted_shortest_path_prefers_lower_cost(client: AsyncClient) -> None:
    token = await register_and_login(client, "weighted-path-admin")
    headers = auth_headers(token)
    for node_id in ("a", "b", "d"):
        await client.post(
            "/graph/nodes",
            json={"id": node_id, "name": node_id, "node_type": "service", "metadata": {}},
            headers=headers,
        )
    await client.post(
        "/graph/edges",
        json={"source_id": "a", "target_id": "b", "dependency_type": "depends_on", "weight": 1.0},
        headers=headers,
    )
    await client.post(
        "/graph/edges",
        json={"source_id": "b", "target_id": "d", "dependency_type": "depends_on", "weight": 1.0},
        headers=headers,
    )
    await client.post(
        "/graph/edges",
        json={"source_id": "a", "target_id": "d", "dependency_type": "uses", "weight": 10.0},
        headers=headers,
    )

    response = await client.get(
        "/graph/traverse/shortest-path-weighted",
        params={"start_id": "a", "target_id": "d"},
        headers=headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["node_ids"] == ["a", "b", "d"]
    assert body["total_cost"] == pytest.approx(2.0)


async def test_weighted_shortest_path_returns_404_when_unreachable(client: AsyncClient) -> None:
    token = await register_and_login(client, "weighted-path-admin-2")
    headers = auth_headers(token)
    for node_id in ("x", "y"):
        await client.post(
            "/graph/nodes",
            json={"id": node_id, "name": node_id, "node_type": "service", "metadata": {}},
            headers=headers,
        )

    response = await client.get(
        "/graph/traverse/shortest-path-weighted",
        params={"start_id": "x", "target_id": "y"},
        headers=headers,
    )

    assert response.status_code == 404


async def test_max_flow_returns_flow_value_and_min_cut(client: AsyncClient) -> None:
    token = await register_and_login(client, "maxflow-admin")
    headers = auth_headers(token)
    for node_id in ("s", "a", "t"):
        await client.post(
            "/graph/nodes",
            json={"id": node_id, "name": node_id, "node_type": "service", "metadata": {}},
            headers=headers,
        )
    await client.post(
        "/graph/edges",
        json={"source_id": "s", "target_id": "a", "dependency_type": "depends_on", "weight": 5.0},
        headers=headers,
    )
    await client.post(
        "/graph/edges",
        json={"source_id": "a", "target_id": "t", "dependency_type": "depends_on", "weight": 3.0},
        headers=headers,
    )

    response = await client.get(
        "/graph/max-flow", params={"source_id": "s", "sink_id": "t"}, headers=headers
    )

    assert response.status_code == 200
    body = response.json()
    assert body["max_flow"] == pytest.approx(3.0)
    assert [(e["source_id"], e["target_id"]) for e in body["min_cut_edges"]] == [("a", "t")]


async def test_delete_node_cascades_edges(client: AsyncClient) -> None:
    token = await register_and_login(client, "delete-admin")
    await _seed_chain_graph(client, token)
    headers = auth_headers(token)

    delete_response = await client.delete("/graph/nodes/b", headers=headers)
    assert delete_response.status_code == 204

    edges = await client.get("/graph/edges", headers=headers)
    assert edges.json() == []
