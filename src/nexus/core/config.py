"""
config.py

Application settings, loaded from environment variables / a local .env
file via pydantic-settings. DATABASE_URL defaults to a local SQLite file
so the app is runnable without any external services; docker-compose.yml
and CI point it at a real PostgreSQL instance via asyncpg.
"""

from functools import lru_cache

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

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()
