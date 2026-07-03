"""
Job and JobExecution models — the core of the scheduler.

Job: what needs to run (type, payload, schedule, state machine)
JobExecution: one row per attempt (initial + retries)
"""
import enum
import uuid
from datetime import datetime

from sqlalchemy import (
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel


class JobType(str, enum.Enum):
    immediate = "immediate"
    delayed = "delayed"
    scheduled = "scheduled"
    cron = "cron"
    batch = "batch"


class JobStatus(str, enum.Enum):
    draft = "draft"
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"
    dead = "dead"


class ExecutionStatus(str, enum.Enum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    timed_out = "timed_out"


class Job(BaseModel):
    __tablename__ = "jobs"
    __table_args__ = (
        Index("ix_jobs_queue_id", "queue_id"),
        Index("ix_jobs_status", "status"),
        Index("ix_jobs_scheduled_at", "scheduled_at"),
        Index("ix_jobs_status_scheduled_at", "status", "scheduled_at"),
    )

    queue_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("queues.id", ondelete="CASCADE"),
        nullable=False,
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    job_type: Mapped[JobType] = mapped_column(
        Enum(JobType, name="job_type_enum"),
        default=JobType.immediate,
        nullable=False,
    )
    payload: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    priority: Mapped[int] = mapped_column(SmallInteger, default=0, nullable=False)
    status: Mapped[JobStatus] = mapped_column(
        Enum(JobStatus, name="job_status_enum"),
        default=JobStatus.pending,
        nullable=False,
    )
    scheduled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cron_expression: Mapped[str | None] = mapped_column(String(100), nullable=True)
    timeout_seconds: Mapped[int] = mapped_column(Integer, default=300, nullable=False)
    max_retries: Mapped[int | None] = mapped_column(Integer, nullable=True)
    retry_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    # Relationships
    queue: Mapped["Queue"] = relationship(  # noqa: F821
        "Queue", back_populates="jobs", lazy="select"
    )
    executions: Mapped[list["JobExecution"]] = relationship(
        "JobExecution",
        back_populates="job",
        cascade="all, delete-orphan",
        lazy="select",
    )
    dlq_entry: Mapped["DeadLetterEntry | None"] = relationship(  # noqa: F821
        "DeadLetterEntry",
        back_populates="job",
        cascade="all, delete-orphan",
        uselist=False,
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<Job id={self.id} name={self.name!r} status={self.status}>"


class JobExecution(BaseModel):
    __tablename__ = "job_executions"
    __table_args__ = (
        Index("ix_job_executions_job_id", "job_id"),
        Index("ix_job_executions_status", "status"),
        Index("ix_job_executions_worker_id", "worker_id"),
        Index("ix_job_executions_status_scheduled_at", "status", "scheduled_at"),
    )

    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("jobs.id", ondelete="CASCADE"),
        nullable=False,
    )
    worker_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("workers.id", ondelete="SET NULL"),
        nullable=True,
    )
    attempt_number: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[ExecutionStatus] = mapped_column(
        Enum(ExecutionStatus, name="execution_status_enum"),
        default=ExecutionStatus.pending,
        nullable=False,
    )
    scheduled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
    claimed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    started_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    result: Mapped[dict | None] = mapped_column(JSONB, nullable=True)
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    job: Mapped["Job"] = relationship("Job", back_populates="executions", lazy="select")
    worker: Mapped["Worker | None"] = relationship(  # noqa: F821
        "Worker", back_populates="executions", lazy="select"
    )
    logs: Mapped[list["ExecutionLog"]] = relationship(  # noqa: F821
        "ExecutionLog",
        back_populates="execution",
        cascade="all, delete-orphan",
        lazy="select",
    )
    dlq_entry: Mapped["DeadLetterEntry | None"] = relationship(  # noqa: F821
        "DeadLetterEntry",
        back_populates="last_execution",
        foreign_keys="DeadLetterEntry.last_execution_id",
        lazy="select",
    )

    def __repr__(self) -> str:
        return f"<JobExecution id={self.id} attempt={self.attempt_number} status={self.status}>"
