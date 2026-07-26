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


async def test_risk_ranking_orders_most_critical_first(client: AsyncClient) -> None:
    token = await register_and_login(client, "risk-admin")
    await _seed_chain_graph(client, token)

    response = await client.get("/analysis/risk", headers=auth_headers(token))

    assert response.status_code == 200
    scores = response.json()["scores"]
    assert [score["node_id"] for score in scores] == ["c", "b", "a"]
    assert scores[0]["criticality_score"] == 1.0


async def test_spof_respects_threshold(client: AsyncClient) -> None:
    token = await register_and_login(client, "spof-admin")
    await _seed_chain_graph(client, token)

    response = await client.get(
        "/analysis/spof", params={"threshold": 0.6}, headers=auth_headers(token)
    )

    assert response.status_code == 200
    assert [score["node_id"] for score in response.json()["scores"]] == ["c"]


async def test_weighted_risk_defaults_to_structural_score(client: AsyncClient) -> None:
    token = await register_and_login(client, "weighted-risk-admin")
    await _seed_chain_graph(client, token)

    response = await client.get("/analysis/risk/weighted", headers=auth_headers(token))

    assert response.status_code == 200
    scores = {s["node_id"]: s for s in response.json()["scores"]}
    assert scores["c"]["likelihood"] == 1.0
    assert scores["c"]["weighted_score"] == scores["c"]["criticality_score"]


async def test_weighted_risk_applies_risk_level_metadata(client: AsyncClient) -> None:
    token = await register_and_login(client, "weighted-risk-admin-2")
    headers = auth_headers(token)
    for node_id, metadata in (("a", {}), ("b", {}), ("c", {"risk_level": "low"})):
        await client.post(
            "/graph/nodes",
            json={"id": node_id, "name": node_id, "node_type": "service", "metadata": metadata},
            headers=headers,
        )
    for source, target in (("a", "b"), ("b", "c")):
        await client.post(
            "/graph/edges",
            json={"source_id": source, "target_id": target, "dependency_type": "depends_on"},
            headers=headers,
        )

    response = await client.get("/analysis/risk/weighted", headers=headers)

    assert response.status_code == 200
    scores = {s["node_id"]: s for s in response.json()["scores"]}
    assert scores["c"]["criticality_score"] == 1.0
    assert scores["c"]["likelihood"] == 0.25
    assert scores["c"]["weighted_score"] == 0.25
