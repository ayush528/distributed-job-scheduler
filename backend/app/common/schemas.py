"""
Common schemas shared across all feature modules.

Includes:
  - PaginationParams: standard limit/offset query params
  - PaginatedResponse: generic paginated list response
  - MessageResponse: simple message acknowledgement
"""
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


class PaginationParams(BaseModel):
    """Standard pagination query parameters."""
    limit: int = Field(default=20, ge=1, le=200, description="Number of items to return")
    offset: int = Field(default=0, ge=0, description="Number of items to skip")


class PaginatedResponse(BaseModel, Generic[T]):
    """
    Generic paginated response wrapper.

    All list endpoints return this shape so the frontend can
    implement consistent pagination UI.
    """
    items: list[T]
    total: int
    limit: int
    offset: int

    @property
    def has_more(self) -> bool:
        return self.offset + self.limit < self.total


class MessageResponse(BaseModel):
    """Simple acknowledgement response."""
    message: str


class IDResponse(BaseModel):
    """Response containing just an ID (e.g. after creation)."""
    id: str
