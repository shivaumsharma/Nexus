from httpx import AsyncClient

from tests.api.conftest import auth_headers, register_and_login


async def _seed_chain_graph(client: AsyncClient, token: str) -> None:
    headers = auth_headers(token)
    for node_id in ("a", "b", "c"):
        await client.post(
            "/graph/nodes",
            json={"id": node_id, "name": node_id, "node_type": "service", "metadata": {}},
            headers=headers,
        )
    for source, target in (("a", "b"), ("b", "c")):
        await client.post(
            "/graph/edges",
            json={"source_id": source, "target_id": target, "dependency_type": "depends_on"},
            headers=headers,
        )


async def test_cascading_failure_reports_dependents_in_order(client: AsyncClient) -> None:
    token = await register_and_login(client, "sim-admin")
    await _seed_chain_graph(client, token)

    response = await client.post(
        "/simulation/cascading-failure",
        json={"failed_node_id": "c"},
        headers=auth_headers(token),
    )

    assert response.status_code == 200
    body = response.json()
    assert body["failed_node_id"] == "c"
    assert body["total_impacted"] == 2
    assert [impact["node_id"] for impact in body["impacted"]] == ["b", "a"]


async def test_cascading_failure_unknown_node_returns_404(client: AsyncClient) -> None:
    token = await register_and_login(client, "sim-admin-2")

    response = await client.post(
        "/simulation/cascading-failure",
        json={"failed_node_id": "unknown"},
        headers=auth_headers(token),
    )

    assert response.status_code == 404
