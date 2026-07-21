from httpx import AsyncClient

from tests.api.conftest import auth_headers, register_and_login


async def test_first_registered_user_is_bootstrapped_admin(client: AsyncClient) -> None:
    response = await client.post(
        "/auth/register", json={"username": "first-user", "password": "password123"}
    )

    assert response.status_code == 201
    assert response.json()["role"] == "admin"


async def test_second_registered_user_defaults_to_viewer(client: AsyncClient) -> None:
    await client.post("/auth/register", json={"username": "admin-user", "password": "password123"})
    response = await client.post(
        "/auth/register", json={"username": "regular-user", "password": "password123"}
    )

    assert response.status_code == 201
    assert response.json()["role"] == "viewer"


async def test_duplicate_registration_is_rejected(client: AsyncClient) -> None:
    payload = {"username": "dup", "password": "password123"}
    await client.post("/auth/register", json=payload)
    response = await client.post("/auth/register", json=payload)

    assert response.status_code == 409


async def test_login_succeeds_with_correct_credentials(client: AsyncClient) -> None:
    await client.post("/auth/register", json={"username": "alice", "password": "password123"})

    response = await client.post(
        "/auth/login", data={"username": "alice", "password": "password123"}
    )

    assert response.status_code == 200
    assert response.json()["token_type"] == "bearer"
    assert response.json()["access_token"]


async def test_login_fails_with_wrong_password(client: AsyncClient) -> None:
    await client.post("/auth/register", json={"username": "bob", "password": "password123"})

    response = await client.post(
        "/auth/login", data={"username": "bob", "password": "wrong-password"}
    )

    assert response.status_code == 401


async def test_me_returns_current_user(client: AsyncClient) -> None:
    token = await register_and_login(client, "carol")

    response = await client.get("/auth/me", headers=auth_headers(token))

    assert response.status_code == 200
    assert response.json()["username"] == "carol"


async def test_me_without_token_is_unauthorized(client: AsyncClient) -> None:
    response = await client.get("/auth/me")

    assert response.status_code == 401


async def test_admin_can_promote_another_user(client: AsyncClient) -> None:
    admin_token = await register_and_login(client, "admin-promoter")
    await client.post("/auth/register", json={"username": "trainee", "password": "password123"})

    response = await client.patch(
        "/auth/users/trainee/role",
        json={"role": "analyst"},
        headers=auth_headers(admin_token),
    )

    assert response.status_code == 200
    assert response.json()["role"] == "analyst"


async def test_non_admin_cannot_promote_users(client: AsyncClient) -> None:
    await client.post("/auth/register", json={"username": "admin-2", "password": "password123"})
    viewer_token = await register_and_login(client, "viewer-2")

    response = await client.patch(
        "/auth/users/admin-2/role",
        json={"role": "admin"},
        headers=auth_headers(viewer_token),
    )

    assert response.status_code == 403
