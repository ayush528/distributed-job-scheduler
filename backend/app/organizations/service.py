"""
Organization service — CRUD + authorization.
"""
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import Conflict, NotFound, OrganizationNotFound, PermissionDenied
from app.organizations.models import Organization
from app.organizations.repository import OrganizationRepository
from app.users.models import User


class OrganizationService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = OrganizationRepository(db)

    async def create(self, name: str, slug: str, actor: User) -> Organization:
        if await self.repo.get_by_slug(slug):
            raise Conflict(f"Organization with slug '{slug}' already exists.")
        if await self.repo.get_by_name(name):
            raise Conflict(f"Organization with name '{name}' already exists.")
        org = await self.repo.create(name=name, slug=slug)
        return org

    async def get(self, org_id: uuid.UUID, actor: User) -> Organization:
        org = await self.repo.get_by_id(org_id)
        if not org:
            raise OrganizationNotFound()
        return org

    async def update(self, org_id: uuid.UUID, actor: User, **kwargs) -> Organization:
        org = await self.get(org_id, actor)
        if kwargs.get("name") and kwargs["name"] != org.name:
            if await self.repo.get_by_name(kwargs["name"]):
                raise Conflict("Organization name already taken.")
        return await self.repo.update(org, **kwargs)

    async def delete(self, org_id: uuid.UUID, actor: User) -> None:
        org = await self.get(org_id, actor)
        await self.repo.delete(org)
