"""
Execution logs schemas, repository, and router.
"""
import uuid
from datetime import datetime

from pydantic import BaseModel

from app.logs.models import LogLevel


class ExecutionLogResponse(BaseModel):
    id: uuid.UUID
    execution_id: uuid.UUID
    level: LogLevel
    message: str
    metadata_: dict | None = None
    logged_at: datetime

    model_config = {"from_attributes": True}
