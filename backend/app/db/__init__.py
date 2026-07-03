"""
db package: exposes Base (for Alembic model discovery) and get_db dependency.
"""
from app.db.base import Base, BaseModel, TimestampMixin, UUIDMixin
from app.db.session import AsyncSessionLocal, close_db, engine, get_db

__all__ = [
    "Base",
    "BaseModel",
    "UUIDMixin",
    "TimestampMixin",
    "engine",
    "AsyncSessionLocal",
    "get_db",
    "close_db",
]
