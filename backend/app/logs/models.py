"""
ExecutionLog model — structured per-execution logs queryable by level.
"""
import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, ForeignKey, Index, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import BaseModel


class LogLevel(str, enum.Enum):
    debug = "debug"
    info = "info"
    warn = "warn"
    error = "error"


class ExecutionLog(BaseModel):
    __tablename__ = "execution_logs"
    __table_args__ = (
        Index("ix_execution_logs_execution_id", "execution_id"),
        Index("ix_execution_logs_logged_at", "logged_at"),
    )

    execution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("job_executions.id", ondelete="CASCADE"),
        nullable=False,
    )
    level: Mapped[LogLevel] = mapped_column(
        Enum(LogLevel, name="log_level_enum"),
        default=LogLevel.info,
        nullable=False,
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_: Mapped[dict | None] = mapped_column(
        "metadata", JSONB, nullable=True
    )
    logged_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    # Relationships
    execution: Mapped["JobExecution"] = relationship(  # noqa: F821
        "JobExecution", back_populates="logs", lazy="select"
    )

    def __repr__(self) -> str:
        return f"<ExecutionLog id={self.id} level={self.level} execution_id={self.execution_id}>"
