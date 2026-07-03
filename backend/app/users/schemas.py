"""
Users schemas — response model for user data.
"""
import uuid

from pydantic import BaseModel, EmailStr


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str | None
    organization_id: uuid.UUID | None
    is_active: bool
    is_superuser: bool

    model_config = {"from_attributes": True}


class UserUpdate(BaseModel):
    full_name: str | None = None
