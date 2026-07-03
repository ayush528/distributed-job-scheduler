"""
DeadLetterEntry model — jobs that exhausted all retries land here.
"""
import uuid
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel


class DeadLetterEntry(BaseModel):
    __tablename__ = "dead_letter_queue"
    __table_args__ = (
        UniqueConstraint("job_id", name="uq_dlq_job_id"),
        Index("ix_dlq_job_id", "job_id"),
    )

    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    last_execution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("job_executions.id", ondelete="CASCADE"),
        nullable=False,
    )
    moved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
    )
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    requeued_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    job: Mapped["Job"] = relationship(  # noqa: F821
        "Job", back_populates="dlq_entry", lazy="select"
    )
    last_execution: Mapped["JobExecution"] = relationship(  # noqa: F821
        "JobExecution",
        back_populates="dlq_entry",
        foreign_keys=[last_execution_id],
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<DeadLetterEntry id={self.id} job_id={self.job_id}>"
