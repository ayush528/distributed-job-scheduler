"""
DLQ schemas.
"""
import uuid
from datetime import datetime

from pydantic import BaseModel


class DLQEntryResponse(BaseModel):
    id: uuid.UUID
    job_id: uuid.UUID
    last_execution_id: uuid.UUID
    moved_at: datetime
    reason: str | None
    requeued_at: datetime | None

    model_config = {"from_attributes": True}
