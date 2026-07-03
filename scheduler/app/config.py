"""
Scheduler service configuration.
"""
from functools import lru_cache
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict


class SchedulerSettings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    DATABASE_URL: str

    # ── Polling intervals ─────────────────────────────────────────────────────
    SCHEDULER_POLL_INTERVAL_SECONDS: float = 5.0
    # How far ahead to look for cron jobs that are about to be due
    SCHEDULER_CRON_LOOKAHEAD_SECONDS: int = 60
    # Max jobs to enqueue per poll cycle (prevents thundering herd)
    SCHEDULER_BATCH_SIZE: int = 100

    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: Literal["json", "text"] = "json"

    @property
    def sync_database_url(self) -> str:
        url = self.DATABASE_URL
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url


@lru_cache(maxsize=1)
def get_settings() -> SchedulerSettings:
    return SchedulerSettings()


settings = get_settings()
