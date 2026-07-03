"""
Database session management using SQLAlchemy 2.x async engine.

Design decisions:
  - Async engine with psycopg3: best performance for async FastAPI.
  - NullPool for tests: avoids connection pool issues between test cases.
  - get_db() is the FastAPI dependency used by all routers.
"""
from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from app.core.config import settings

# ── Engine factory ────────────────────────────────────────────────────────────

def _build_engine(database_url: str, *, echo: bool = False) -> AsyncEngine:
    """
    Create an async SQLAlchemy engine.

    Uses NullPool in test mode to avoid connection pool state leaking
    between test cases. In production, uses the default connection pool.
    """
    kwargs: dict = {
        "echo": echo,
        "future": True,
    }
    if settings.is_test:
        kwargs["poolclass"] = NullPool

    return create_async_engine(database_url, **kwargs)


# Module-level engine and session factory (singletons)
engine: AsyncEngine = _build_engine(
    settings.async_database_url,
    echo=settings.DEBUG,
)

AsyncSessionLocal: async_sessionmaker[AsyncSession] = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,  # Allow access to attrs after commit
    autocommit=False,
    autoflush=False,
)


# ── FastAPI dependency ────────────────────────────────────────────────────────

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency that yields an async DB session.

    Usage:
        @router.get("/")
        async def endpoint(db: AsyncSession = Depends(get_db)):
            ...

    The session is committed on success and rolled back on exception.
    This ensures every request leaves the DB in a consistent state.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


# ── Lifecycle helpers ─────────────────────────────────────────────────────────

async def close_db() -> None:
    """Dispose the engine connection pool. Call on application shutdown."""
    await engine.dispose()
