"""
session.py

Async SQLAlchemy engine/session setup. The default engine/sessionmaker
are built from application Settings (PostgreSQL in production via
docker-compose, SQLite for local dev by default); tests build their own
engine pointed at an isolated SQLite database and override the get_db
FastAPI dependency.
"""

from collections.abc import AsyncGenerator
from typing import Any

from sqlalchemy import event
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import Pool

from nexus.core.config import get_settings


def build_engine(
    database_url: str,
    *,
    poolclass: type[Pool] | None = None,
    connect_args: dict[str, Any] | None = None,
) -> AsyncEngine:
    kwargs: dict[str, Any] = {"echo": False}
    if poolclass is not None:
        kwargs["poolclass"] = poolclass
    if connect_args is not None:
        kwargs["connect_args"] = connect_args

    engine = create_async_engine(database_url, **kwargs)

    if database_url.startswith("sqlite"):
        # SQLite ignores FK constraints unless explicitly enabled per
        # connection; Postgres enforces them natively.
        @event.listens_for(engine.sync_engine, "connect")
        def _enable_sqlite_foreign_keys(dbapi_connection, _connection_record) -> None:  # type: ignore[no-untyped-def]
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


def build_sessionmaker(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


settings = get_settings()
engine = build_engine(settings.database_url)
AsyncSessionLocal = build_sessionmaker(engine)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session


async def init_db(target_engine: AsyncEngine | None = None) -> None:
    """
    Create all tables directly from the ORM metadata. Handy for local
    SQLite dev/tests; production schema changes go through Alembic.
    """

    from nexus.models.base import Base

    target = target_engine or engine
    async with target.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
