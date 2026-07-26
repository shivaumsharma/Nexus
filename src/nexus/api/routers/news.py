"""
news.py

Live "latest & trending" news for a graph node's real-world material or
supplier, proxied server-side through NewsAPI.org so the API key never
reaches the browser.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status

from nexus.api.deps import require_role
from nexus.core.news_client import NewsUnavailableError, fetch_latest_news
from nexus.core.rbac import Role

router = APIRouter(prefix="/news", tags=["news"])


@router.get("", dependencies=[Depends(require_role(Role.VIEWER))])
async def get_news(q: str = Query(min_length=2, max_length=200)) -> dict[str, Any]:
    try:
        articles = await fetch_latest_news(q)
    except NewsUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
    return {"query": q, "articles": articles}
