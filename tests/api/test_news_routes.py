from httpx import AsyncClient

from nexus.api.routers import news as news_router
from nexus.core.news_client import NewsUnavailableError
from tests.api.conftest import auth_headers, register_and_login


async def test_news_returns_articles_from_the_client(client: AsyncClient, monkeypatch) -> None:
    async def fake_fetch(query: str, page_size: int = 5):
        assert query == "rare earth magnets"
        return [
            {
                "title": "Example headline",
                "source": "Example Wire",
                "url": "https://example.com",
                "published_at": "2026-07-01T00:00:00Z",
                "description": None,
            }
        ]

    monkeypatch.setattr(news_router, "fetch_latest_news", fake_fetch)

    token = await register_and_login(client, "news-viewer")
    response = await client.get(
        "/news", params={"q": "rare earth magnets"}, headers=auth_headers(token)
    )

    assert response.status_code == 200
    body = response.json()
    assert body["query"] == "rare earth magnets"
    assert body["articles"][0]["title"] == "Example headline"


async def test_news_unavailable_returns_502(client: AsyncClient, monkeypatch) -> None:
    async def fake_fetch(query: str, page_size: int = 5):
        raise NewsUnavailableError("No NEWS_API_KEY configured.")

    monkeypatch.setattr(news_router, "fetch_latest_news", fake_fetch)

    token = await register_and_login(client, "news-viewer-2")
    response = await client.get("/news", params={"q": "copper"}, headers=auth_headers(token))

    assert response.status_code == 502


async def test_news_requires_authentication(client: AsyncClient) -> None:
    response = await client.get("/news", params={"q": "copper"})

    assert response.status_code == 401
