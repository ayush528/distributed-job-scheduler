"""
Job schemas — request/response models for jobs.
"""
import uuid
from datetime import datetime

from pydantic import BaseModel, Field, model_validator

from app.jobs.models import JobStatus, JobType


class JobCreate(BaseModel):
    name: str = Field(max_length=255)
    job_type: JobType = JobType.immediate
    payload: dict | None = None
    priority: int = Field(default=0, ge=0, le=100)
    scheduled_at: datetime | None = None
    cron_expression: str | None = Field(default=None, max_length=100)
    timeout_seconds: int = Field(default=300, ge=1, le=86400)
    max_retries: int | None = Field(default=None, ge=0, le=100)

    @model_validator(mode="after")
    def validate_job_type_fields(self):
        if self.job_type == JobType.delayed and not self.scheduled_at:
            raise ValueError("scheduled_at is required for delayed jobs")
        if self.job_type == JobType.cron and not self.cron_expression:
            raise ValueError("cron_expression is required for cron jobs")
        return self


class JobUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    priority: int | None = Field(default=None, ge=0, le=100)
    timeout_seconds: int | None = Field(default=None, ge=1, le=86400)


class JobResponse(BaseModel):
    id: uuid.UUID
    queue_id: uuid.UUID
    name: str
    job_type: JobType
    payload: dict | None
    priority: int
    status: JobStatus
    scheduled_at: datetime | None
    cron_expression: str | None
    timeout_seconds: int
    max_retries: int | None
    retry_count: int
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
