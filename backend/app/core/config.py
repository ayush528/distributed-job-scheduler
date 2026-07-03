"""
Centralized application configuration via pydantic-settings.
All values are read from environment variables (or .env file).
"""
from functools import lru_cache
from typing import Literal

from pydantic import AnyUrl, PostgresDsn, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ──────────────────────────────────────────────────────────
    APP_NAME: str = "Distributed Job Scheduler"
    APP_VERSION: str = "0.1.0"
    ENVIRONMENT: Literal["development", "staging", "production", "test"] = "development"
    DEBUG: bool = False

    # ── API ───────────────────────────────────────────────────────────────────
    API_V1_PREFIX: str = "/api/v1"
    ALLOWED_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:5173"]

    # ── Database ──────────────────────────────────────────────────────────────
    DATABASE_URL: str  # e.g. postgresql+psycopg://user:pass@host:5432/db
    TEST_DATABASE_URL: str = ""

    # ── Authentication ────────────────────────────────────────────────────────
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # ── Worker ────────────────────────────────────────────────────────────────
    WORKER_POLL_INTERVAL_SECONDS: float = 2.0
    WORKER_HEARTBEAT_INTERVAL_SECONDS: float = 15.0
    WORKER_HEARTBEAT_TIMEOUT_SECONDS: float = 60.0
    WORKER_MAX_CONCURRENCY: int = 5

    # ── Scheduler ─────────────────────────────────────────────────────────────
    SCHEDULER_POLL_INTERVAL_SECONDS: float = 5.0
    SCHEDULER_CRON_LOOKAHEAD_SECONDS: int = 60

    # ── Logging ───────────────────────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"
    LOG_FORMAT: Literal["json", "text"] = "json"

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def validate_database_url(cls, v: str) -> str:
        if not v:
            raise ValueError("DATABASE_URL must be set")
        return v

    @property
    def is_test(self) -> bool:
        return self.ENVIRONMENT == "test"

    @property
    def effective_database_url(self) -> str:
        """Return TEST_DATABASE_URL in test environment if set."""
        if self.is_test and self.TEST_DATABASE_URL:
            return self.TEST_DATABASE_URL
        return self.DATABASE_URL

    @property
    def async_database_url(self) -> str:
        """Ensure async driver prefix for SQLAlchemy async engine."""
        url = self.effective_database_url
        # psycopg3 async driver
        if url.startswith("postgresql://"):
            return url.replace("postgresql://", "postgresql+psycopg://", 1)
        return url


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance (singleton)."""
    return Settings()


# Module-level convenience alias
settings = get_settings()
