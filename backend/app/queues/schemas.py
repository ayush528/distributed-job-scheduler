"""
Queue schemas.
"""
import uuid

from pydantic import BaseModel, Field


class QueueCreate(BaseModel):
    name: str = Field(max_length=255)
    slug: str = Field(max_length=100, pattern=r"^[a-z0-9-]+$")
    concurrency_limit: int = Field(default=10, ge=1, le=1000)
    priority: int = Field(default=0, ge=0)


class QueueUpdate(BaseModel):
    name: str | None = Field(default=None, max_length=255)
    concurrency_limit: int | None = Field(default=None, ge=1, le=1000)
    priority: int | None = Field(default=None, ge=0)


class QueueResponse(BaseModel):
    id: uuid.UUID
    project_id: uuid.UUID
    name: str
    slug: str
    concurrency_limit: int
    is_paused: bool
    priority: int

    model_config = {"from_attributes": True}
