import enum
from datetime import datetime

from sqlalchemy import ARRAY, DateTime, Enum, Index, Integer, String
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel


class WorkerStatus(str, enum.Enum):
    starting = "starting"
    idle = "idle"
    busy = "busy"
    draining = "draining"
    dead = "dead"


class Worker(BaseModel):
    __tablename__ = "workers"
    __table_args__ = (
        Index("ix_workers_status", "status"),
        Index("ix_workers_last_heartbeat_at", "last_heartbeat_at"),
    )

    hostname: Mapped[str] = mapped_column(String(255), nullable=False)
    pid: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[WorkerStatus] = mapped_column(
        Enum(WorkerStatus, name="worker_status_enum"),
        default=WorkerStatus.starting,
        nullable=False,
    )
    queues: Mapped[list[str] | None] = mapped_column(
        ARRAY(String), nullable=True  # None means "all queues"
    )
    max_concurrency: Mapped[int] = mapped_column(Integer, default=5, nullable=False)
    current_jobs: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    last_heartbeat_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    # Relationships
    executions: Mapped[list["JobExecution"]] = relationship(  # noqa: F821
        "JobExecution", back_populates="worker", lazy="select"
    )

    def __repr__(self) -> str:
        return f"<Worker id={self.id} hostname={self.hostname!r} status={self.status}>"
