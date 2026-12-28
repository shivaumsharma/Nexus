"""
config.py

Application settings, loaded from environment variables / a local .env
file via pydantic-settings. DATABASE_URL defaults to a local SQLite file
so the app is runnable without any external services; docker-compose.yml
and CI point it at a real PostgreSQL instance via asyncpg.
"""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Nexus"
    database_url: str = "sqlite+aiosqlite:///./dev.db"

    jwt_secret_key: str = "dev-secret-change-me-before-deploying-to-production"
    jwt_algorithm: str = "HS256"
    jwt_expires_minutes: int = 30

    # Server-side only -- never sent to the browser. NewsAPI's free tier also
    # blocks direct browser requests (no CORS headers), so this must be
    # proxied through our own backend regardless.
    news_api_key: str | None = None

    # Optional. Without Redis the app still works: caching is off and /jobs
    # returns 503.
    redis_url: str | None = None
    cache_enabled: bool = True
    cache_ttl_seconds: int = Field(default=300, gt=0)

    # /metrics has no login. Turn it off where the app is open to the internet.
    metrics_enabled: bool = True

    # Background jobs
    simulation_workers: int = Field(default=4, ge=1)
    job_timeout_seconds: int = Field(default=600, gt=0)
    job_result_ttl_seconds: int = Field(default=3600, gt=0)
    max_queued_jobs: int = Field(default=50, ge=1)
    max_sweep_scenarios: int = Field(default=300_000, ge=1)

    # Optional. The Go import validator (services/import-validator).
    validator_url: str | None = None

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()
