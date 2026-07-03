"""
Worker service configuration.
Mirrors backend settings but worker-specific defaults.
"""
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class WorkerSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Database ──────────────────────────────────────────────────────────────
    DATABASE_URL: str

    # ── Worker identity ───────────────────────────────────────────────────────
    WORKER_ID: str = ""          # Auto-generated on startup if empty
    WORKER_QUEUES: str = "*"     # Comma-separated queue slugs, or "*" for all
    WORKER_MAX_CONCURRENCY: int = 5

    # ── Polling ───────────────────────────────────────────────────────────────
    WORKER_POLL_INTERVAL_SECONDS: float = 2.0
    WORKER_HEARTBEAT_INTERVAL_SECONDS: float = 15.0
    WORKER_HEARTBEAT_TIMEOUT_SECONDS: float = 60.0

    # ── Job execution ─────────────────────────────────────────────────────────
    WORKER_JOB_TIMEOUT_SECONDS: int = 300

    # ── Logging ───────────────────────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: Literal["json", "text"] = "json"

    @property
    def queue_list(self) -> list[str] | None:
        """Return list of queue slugs to subscribe to, or None for all."""
        if self.WORKER_QUEUES == "*":
            return None
        return [q.strip() for q in self.WORKER_QUEUES.split(",") if q.strip()]

    @property
    def sync_database_url(self) -> str:
        """Synchronous database URL for SQLAlchemy (worker uses sync sessions)."""
        url = self.DATABASE_URL
        if "postgresql+psycopg://" in url:
            return url
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url


@lru_cache(maxsize=1)
def get_settings() -> WorkerSettings:
    return WorkerSettings()


settings = get_settings()
