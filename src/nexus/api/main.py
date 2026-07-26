"""
main.py

FastAPI application factory: wires up routers, maps domain exceptions
(nexus.graph.exceptions) to HTTP status codes, and -- for local SQLite
dev only -- creates tables on startup so the app is runnable with zero
setup. Production (PostgreSQL) schema changes go through Alembic.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from nexus.api.routers import analysis, auth, demo, graph, news, recommendation, simulation
from nexus.core.config import get_settings
from nexus.db.session import init_db
from nexus.graph.exceptions import (
    DuplicateEdgeError,
    DuplicateNodeError,
    EdgeNotFoundError,
    GraphCycleError,
    GraphError,
    InvalidEdgeError,
    NodeNotFoundError,
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    if get_settings().is_sqlite:
        await init_db()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, lifespan=lifespan)

    app.include_router(auth.router)
    app.include_router(graph.router)
    app.include_router(simulation.router)
    app.include_router(analysis.router)
    app.include_router(recommendation.router)
    app.include_router(demo.router)
    app.include_router(news.router)

    @app.exception_handler(NodeNotFoundError)
    @app.exception_handler(EdgeNotFoundError)
    async def not_found_handler(request: Request, exc: GraphError) -> JSONResponse:
        return JSONResponse(status_code=404, content={"detail": str(exc)})

    @app.exception_handler(DuplicateNodeError)
    @app.exception_handler(DuplicateEdgeError)
    async def conflict_handler(request: Request, exc: GraphError) -> JSONResponse:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    @app.exception_handler(InvalidEdgeError)
    @app.exception_handler(GraphCycleError)
    async def bad_request_handler(request: Request, exc: GraphError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.exception_handler(GraphError)
    async def graph_error_handler(request: Request, exc: GraphError) -> JSONResponse:
        return JSONResponse(status_code=400, content={"detail": str(exc)})

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
