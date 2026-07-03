"""
Alembic environment configuration.

Key design decisions:
  - DATABASE_URL is sourced from app.core.config.settings, NOT from alembic.ini.
    This ensures a single source of truth and no secrets in version control.
  - We use synchronous psycopg driver for migrations (psycopg[binary] without async).
    Alembic's run_migrations_online() is synchronous by design.
  - target_metadata points to Base.metadata so autogenerate works correctly.
    All models must be imported before this file is loaded (see import block below).
"""
import sys
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

# Ensure the backend root is on sys.path so `app` is importable.
# Path(__file__) = <backend_root>/alembic/env.py
# parents[0]  = <backend_root>/alembic/
# parents[1]  = <backend_root>/          ← this is what we want
_backend_root = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_backend_root))

# ── Model imports (Alembic autogenerate needs all models in metadata) ─────────
from app.db.base import Base  # noqa: F401 — registers metadata

# Domain models (all must be imported for autogenerate to detect them)
from app.organizations.models import Organization  # noqa: F401
from app.users.models import User  # noqa: F401
from app.projects.models import Project  # noqa: F401
from app.queues.models import Queue  # noqa: F401
from app.retries.models import RetryPolicy  # noqa: F401
from app.workers.models import Worker  # noqa: F401
from app.jobs.models import Job, JobExecution  # noqa: F401
from app.dlq.models import DeadLetterEntry  # noqa: F401
from app.logs.models import ExecutionLog  # noqa: F401

from app.core.config import settings

# ── Alembic Config object ─────────────────────────────────────────────────────
config = context.config

# Override sqlalchemy.url with value from our settings
# Use sync URL (no +psycopg async prefix) for Alembic
sync_url = settings.effective_database_url
if "+psycopg" in sync_url and "async" not in sync_url:
    # Already a sync psycopg3 URL — use as-is
    pass
elif sync_url.startswith("postgresql+asyncpg://"):
    sync_url = sync_url.replace("postgresql+asyncpg://", "postgresql://", 1)

config.set_main_option("sqlalchemy.url", sync_url)

# Configure Python logging from alembic.ini
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# SQLAlchemy metadata object containing all table definitions
target_metadata = Base.metadata


# ── Migration functions ───────────────────────────────────────────────────────

def run_migrations_offline() -> None:
    """
    Run migrations in 'offline' mode (emit SQL to stdout).
    Useful for reviewing what a migration will do without a live DB.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Run migrations in 'online' mode against a live database connection.
    This is the standard path for `alembic upgrade head`.
    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,  # No pooling for migration scripts
    )
    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,           # Detect column type changes
            compare_server_default=True, # Detect default value changes
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
