"""
Project repository.
"""
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.projects.models import Project


class ProjectRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, project_id: uuid.UUID) -> Project | None:
        r = await self.db.execute(select(Project).where(Project.id == project_id))
        return r.scalar_one_or_none()

    async def get_by_org_and_slug(self, org_id: uuid.UUID, slug: str) -> Project | None:
        r = await self.db.execute(
            select(Project).where(Project.organization_id == org_id, Project.slug == slug)
        )
        return r.scalar_one_or_none()

    async def list_by_org(self, org_id: uuid.UUID, limit: int = 20, offset: int = 0) -> tuple[list[Project], int]:
        from sqlalchemy import func, select
        count_q = select(func.count()).select_from(Project).where(Project.organization_id == org_id)
        count_r = await self.db.execute(count_q)
        total = count_r.scalar_one()

        q = select(Project).where(Project.organization_id == org_id).offset(offset).limit(limit)
        r = await self.db.execute(q)
        items = list(r.scalars().all())
        return items, total

    async def create(self, org_id: uuid.UUID, name: str, slug: str, description: str | None = None) -> Project:
        proj = Project(organization_id=org_id, name=name, slug=slug, description=description)
        self.db.add(proj)
        await self.db.flush()
        await self.db.refresh(proj)
        return proj

    async def update(self, proj: Project, **kwargs) -> Project:
        for k, v in kwargs.items():
            setattr(proj, k, v)
        await self.db.flush()
        await self.db.refresh(proj)
        return proj

    async def delete(self, proj: Project) -> None:
        await self.db.delete(proj)
        await self.db.flush()
