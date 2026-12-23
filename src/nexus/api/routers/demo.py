"""
demo.py

Serves a small self-contained HTML/JS page that visualizes the live
graph (fetched from this same API) as an interactive diagram: node size
reflects criticality (from /analysis/risk), and clicking a node calls
/simulation/cascading-failure and highlights the blast radius. Not part
of the versioned REST API surface -- excluded from the OpenAPI schema.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import HTMLResponse, RedirectResponse

router = APIRouter(tags=["demo"])

_STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
_DEMO_HTML_PATH = _STATIC_DIR / "demo.html"
_REPORT_HTML_PATH = _STATIC_DIR / "report.html"


@router.get("/", include_in_schema=False)
async def home() -> RedirectResponse:
    return RedirectResponse("/demo")


@router.get("/demo", response_class=HTMLResponse, include_in_schema=False)
async def demo_page() -> str:
    return _DEMO_HTML_PATH.read_text(encoding="utf-8")


@router.get("/demo/report", response_class=HTMLResponse, include_in_schema=False)
async def demo_report_page() -> str:
    return _REPORT_HTML_PATH.read_text(encoding="utf-8")
