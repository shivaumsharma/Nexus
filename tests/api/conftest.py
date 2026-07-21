from collections.abc import AsyncIterator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker
from sqlalchemy.pool import StaticPool

from nexus.api.main import create_app
from nexus.db.session import build_engine, build_sessionmaker, get_db
from nexus.models.base import Base


@pytest.fixture
async def test_sessionmaker() -> AsyncIterator[async_sessionmaker]:
    engine = build_engine(
        "sqlite+aiosqlite:///:memory:",
        poolclass=StaticPool,
        connect_args={"check_same_thread": False},
    )
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    yield build_sessionmaker(engine)

    await engine.dispose()


@pytest.fixture
def app(test_sessionmaker: async_sessionmaker):
    application = create_app()

    async def _override_get_db():
        async with test_sessionmaker() as session:
            yield session

    application.dependency_overrides[get_db] = _override_get_db
    return application


@pytest.fixture
async def client(app) -> AsyncIterator[AsyncClient]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


async def register_and_login(
    client: AsyncClient, username: str, password: str = "password123"
) -> str:
    """
    Register a user (first registration in a fresh test DB is
    bootstrapped ADMIN) and log in, returning a bearer token.
    """

    await client.post("/auth/register", json={"username": username, "password": password})
    response = await client.post("/auth/login", data={"username": username, "password": password})
    return response.json()["access_token"]


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
