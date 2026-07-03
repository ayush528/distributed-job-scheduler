"""
Retry Policy schemas.
"""
import uuid

from pydantic import BaseModel, Field

from app.retries.models import BackoffType


class RetryPolicyCreate(BaseModel):
    max_retries: int = Field(default=3, ge=0, le=100)
    backoff_type: BackoffType = BackoffType.exponential
    base_delay_seconds: int = Field(default=60, ge=1, le=86400)
    max_delay_seconds: int = Field(default=3600, ge=1, le=86400)


class RetryPolicyUpdate(RetryPolicyCreate):
    pass


class RetryPolicyResponse(BaseModel):
    id: uuid.UUID
    queue_id: uuid.UUID
    max_retries: int
    backoff_type: BackoffType
    base_delay_seconds: int
    max_delay_seconds: int

    model_config = {"from_attributes": True}
