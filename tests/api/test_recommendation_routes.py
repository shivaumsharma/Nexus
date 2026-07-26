from httpx import AsyncClient

from tests.api.conftest import auth_headers, register_and_login


async def _seed_single_sourced_supplier(client: AsyncClient, headers: dict[str, str]) -> None:
    await client.post(
        "/graph/nodes",
        json={"id": "app", "name": "App", "node_type": "application", "metadata": {}},
        headers=headers,
    )
    await client.post(
        "/graph/nodes",
        json={"id": "supplier-a", "name": "Supplier A", "node_type": "supplier", "metadata": {}},
        headers=headers,
    )
    await client.post(
        "/graph/nodes",
        json={"id": "supplier-b", "name": "Supplier B", "node_type": "supplier", "metadata": {}},
        headers=headers,
    )
    await client.post(
        "/graph/edges",
        json={
            "source_id": "app",
            "target_id": "supplier-a",
            "dependency_type": "depends_on",
            "weight": 2.0,
        },
        headers=headers,
    )


async def test_mitigations_recommends_diversification_candidate(client: AsyncClient) -> None:
    token = await register_and_login(client, "mitigation-admin")
    headers = auth_headers(token)
    await _seed_single_sourced_supplier(client, headers)

    response = await client.get(
        "/recommendation/mitigations", params={"threshold": 0.1}, headers=headers
    )

    assert response.status_code == 200
    recs = response.json()["recommendations"]
    assert len(recs) == 1
    rec = recs[0]
    assert rec["node_id"] == "supplier-a"
    assert rec["diversification_candidates"] == ["supplier-b"]
    assert rec["bottleneck_capacity"] == 2.0
    assert rec["projected_criticality_score"] == 0.0
    assert rec["projected_reduction"] == 0.5


async def test_mitigations_no_candidates_when_only_node_of_its_type(client: AsyncClient) -> None:
    token = await register_and_login(client, "mitigation-admin-2")
    headers = auth_headers(token)
    await client.post(
        "/graph/nodes",
        json={"id": "app", "name": "App", "node_type": "application", "metadata": {}},
        headers=headers,
    )
    await client.post(
        "/graph/nodes",
        json={"id": "supplier-a", "name": "Supplier A", "node_type": "supplier", "metadata": {}},
        headers=headers,
    )
    await client.post(
        "/graph/edges",
        json={
            "source_id": "app",
            "target_id": "supplier-a",
            "dependency_type": "depends_on",
            "weight": 1.0,
        },
        headers=headers,
    )

    response = await client.get("/recommendation/mitigations", headers=headers)

    assert response.status_code == 200
    recs = response.json()["recommendations"]
    assert len(recs) == 1
    assert recs[0]["diversification_candidates"] == []
    assert recs[0]["projected_criticality_score"] is None


async def test_mitigations_empty_when_threshold_too_high(client: AsyncClient) -> None:
    token = await register_and_login(client, "mitigation-admin-3")
    headers = auth_headers(token)
    await _seed_single_sourced_supplier(client, headers)

    response = await client.get(
        "/recommendation/mitigations", params={"threshold": 0.9}, headers=headers
    )

    assert response.status_code == 200
    assert response.json()["recommendations"] == []
