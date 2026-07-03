"""
RetryPolicy model — 1:1 with Queue. Defines backoff strategy for retries.
"""
import enum
import uuid

from sqlalchemy import Enum, ForeignKey, Integer, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel


class BackoffType(str, enum.Enum):
    fixed = "fixed"
    linear = "linear"
    exponential = "exponential"


class RetryPolicy(BaseModel):
    __tablename__ = "retry_policies"
    __table_args__ = (
        UniqueConstraint("queue_id", name="uq_retry_policies_queue_id"),
    )

    queue_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("queues.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    max_retries: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    backoff_type: Mapped[BackoffType] = mapped_column(
        Enum(BackoffType, name="backoff_type_enum"),
        default=BackoffType.exponential,
        nullable=False,
    )
    base_delay_seconds: Mapped[int] = mapped_column(Integer, default=60, nullable=False)
    max_delay_seconds: Mapped[int] = mapped_column(Integer, default=3600, nullable=False)

    # Relationships
    queue: Mapped["Queue"] = relationship(  # noqa: F821
        "Queue", back_populates="retry_policy", lazy="select"
    )

    def __repr__(self) -> str:
        return f"<RetryPolicy queue_id={self.queue_id} backoff={self.backoff_type}>"
