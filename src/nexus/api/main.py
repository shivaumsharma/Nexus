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
from redis.exceptions import RedisError

from nexus.api.middleware import ObservabilityMiddleware
from nexus.api.routers import (
    analysis,
    auth,
    demo,
    graph,
    jobs,
    metrics,
    news,
    recommendation,
    simulation,
)
from nexus.core.cache import ResultCache
from nexus.core.config import get_settings
from nexus.core.log_config import configure_logging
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
from nexus.jobs.queue import connect
from nexus.services.import_service import InvalidImportError, ValidatorUnavailableError


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    configure_logging()
    if get_settings().is_sqlite:
        await init_db()
    yield
    if app.state.redis is not None:
        await app.state.redis.aclose(close_connection_pool=True)


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.app_name, lifespan=lifespan)

    app.state.redis = connect(settings.redis_url) if settings.redis_url else None
    app.state.cache = ResultCache(
        app.state.redis if settings.cache_enabled else None, settings.cache_ttl_seconds
    )
    app.add_middleware(ObservabilityMiddleware)

    app.include_router(auth.router)
    app.include_router(graph.router)
    app.include_router(simulation.router)
    app.include_router(analysis.router)
    app.include_router(recommendation.router)
    app.include_router(demo.router)
    app.include_router(news.router)
    app.include_router(jobs.router)
    if settings.metrics_enabled:
        app.include_router(metrics.router)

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

    @app.exception_handler(InvalidImportError)
    async def invalid_import_handler(request: Request, exc: InvalidImportError) -> JSONResponse:
        return JSONResponse(
            status_code=422, content={"detail": str(exc), "problems": exc.problems}
        )

    @app.exception_handler(ValidatorUnavailableError)
    async def validator_handler(request: Request, exc: ValidatorUnavailableError) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": str(exc)})

    @app.exception_handler(RedisError)
    async def redis_handler(request: Request, exc: RedisError) -> JSONResponse:
        return JSONResponse(status_code=503, content={"detail": "Redis is not available."})

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return app


app = create_app()
