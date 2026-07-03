"""
Organization repository.
"""
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.organizations.models import Organization


class OrganizationRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, org_id: uuid.UUID) -> Organization | None:
        r = await self.db.execute(select(Organization).where(Organization.id == org_id))
        return r.scalar_one_or_none()

    async def get_by_slug(self, slug: str) -> Organization | None:
        r = await self.db.execute(select(Organization).where(Organization.slug == slug))
        return r.scalar_one_or_none()

    async def get_by_name(self, name: str) -> Organization | None:
        r = await self.db.execute(select(Organization).where(Organization.name == name))
        return r.scalar_one_or_none()

    async def create(self, name: str, slug: str) -> Organization:
        org = Organization(name=name, slug=slug)
        self.db.add(org)
        await self.db.flush()
        await self.db.refresh(org)
        return org

    async def update(self, org: Organization, **kwargs) -> Organization:
        for k, v in kwargs.items():
            setattr(org, k, v)
        await self.db.flush()
        await self.db.refresh(org)
        return org

    async def delete(self, org: Organization) -> None:
        await self.db.delete(org)
        await self.db.flush()
