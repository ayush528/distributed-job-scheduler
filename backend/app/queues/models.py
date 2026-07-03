"""
Queue model — contains jobs, has concurrency limits and pause/resume.
"""
import uuid

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel


class Queue(BaseModel):
    __tablename__ = "queues"
    __table_args__ = (
        UniqueConstraint("project_id", "slug", name="uq_queues_project_slug"),
        Index("ix_queues_project_id", "project_id"),
        Index("ix_queues_is_paused", "is_paused"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False)
    concurrency_limit: Mapped[int] = mapped_column(Integer, default=10, nullable=False)
    is_paused: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    priority: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Relationships
    project: Mapped["Project"] = relationship(  # noqa: F821
        "Project", back_populates="queues", lazy="select"
    )
    retry_policy: Mapped["RetryPolicy | None"] = relationship(  # noqa: F821
        "RetryPolicy",
        back_populates="queue",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )
    jobs: Mapped[list["Job"]] = relationship(  # noqa: F821
        "Job",
        back_populates="queue",
        cascade="all, delete-orphan",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<Queue id={self.id} slug={self.slug!r} paused={self.is_paused}>"
