"""
SQLAlchemy declarative base and shared model mixins.

Design decisions:
  - UUID primary keys: globally unique, safe for distributed systems,
    no sequential enumeration vulnerability.
  - server_default for timestamps: DB-side generation ensures accuracy
    regardless of application timezone settings.
  - TimestampMixin: applied to every model for free audit trails.
"""
import uuid
from datetime import datetime

from sqlalchemy import DateTime, func, text
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Shared declarative base. All models inherit from this."""
    pass


class UUIDMixin:
    """
    Primary key mixin using PostgreSQL-native UUID generation.

    Uses gen_random_uuid() (pgcrypto) for server-side generation,
    which is cryptographically random and works correctly in concurrent scenarios.
    """
    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        server_default=text("gen_random_uuid()"),
        default=uuid.uuid4,
    )


class TimestampMixin:
    """
    Adds created_at and updated_at to any model.

    server_default ensures the DB sets these, not the application.
    onupdate is handled via a DB trigger (defined in migration) for
    absolute reliability across all update paths.
    """
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
    )


class BaseModel(UUIDMixin, TimestampMixin, Base):
    """
    Full-featured base model combining UUID PK and timestamp audit fields.
    Most domain models should inherit from this.
    """
    __abstract__ = True
