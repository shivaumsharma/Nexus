"""
news_client.py

Thin server-side client for NewsAPI.org (https://newsapi.org). Kept
server-side deliberately: NewsAPI's free tier blocks direct browser
requests (no CORS headers), and this also keeps the API key out of the
browser entirely. Results are cached briefly in-process to stay well
under the free tier's daily request quota.
"""

from __future__ import annotations

import time
from typing import Any

import httpx

from nexus.core.config import get_settings

_CACHE_TTL_SECONDS = 900  # 15 minutes
_cache: dict[str, tuple[float, list[dict[str, Any]]]] = {}


class NewsUnavailableError(Exception):
    """Raised when live news can't be fetched (no key configured, API error, ...)."""


async def fetch_latest_news(query: str, page_size: int = 5) -> list[dict[str, Any]]:
    settings = get_settings()
    if not settings.news_api_key:
        raise NewsUnavailableError("No NEWS_API_KEY configured.")

    cached = _cache.get(query)
    if cached is not None and (time.monotonic() - cached[0]) < _CACHE_TTL_SECONDS:
        return cached[1]

    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.get(
                "https://newsapi.org/v2/everything",
                params={
                    "q": query,
                    "sortBy": "publishedAt",
                    "language": "en",
                    "pageSize": page_size,
                },
                headers={"X-Api-Key": settings.news_api_key},
            )
        response.raise_for_status()
        payload = response.json()
    except httpx.HTTPError as exc:
        raise NewsUnavailableError(str(exc)) from exc

    if payload.get("status") != "ok":
        raise NewsUnavailableError(payload.get("message", "NewsAPI returned an error."))

    articles = [
        {
            "title": article.get("title"),
            "source": (article.get("source") or {}).get("name"),
            "url": article.get("url"),
            "published_at": article.get("publishedAt"),
            "description": article.get("description"),
        }
        for article in payload.get("articles", [])
    ]
    _cache[query] = (time.monotonic(), articles)
    return articles
