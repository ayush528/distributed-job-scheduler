"""
Project service.
"""
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import Conflict, OrganizationNotFound, ProjectNotFound
from app.organizations.repository import OrganizationRepository
from app.projects.models import Project
from app.projects.repository import ProjectRepository
from app.users.models import User


class ProjectService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = ProjectRepository(db)
        self.org_repo = OrganizationRepository(db)

    async def _get_org_or_404(self, org_id: uuid.UUID):
        org = await self.org_repo.get_by_id(org_id)
        if not org:
            raise OrganizationNotFound()
        return org

    async def create(self, org_id: uuid.UUID, name: str, slug: str, description: str | None, actor: User) -> Project:
        await self._get_org_or_404(org_id)
        existing = await self.repo.get_by_org_and_slug(org_id, slug)
        if existing:
            raise Conflict(f"Project with slug '{slug}' already exists in this organization.")
        return await self.repo.create(org_id=org_id, name=name, slug=slug, description=description)

    async def list_by_org(self, org_id: uuid.UUID, actor: User, limit: int = 20, offset: int = 0):
        await self._get_org_or_404(org_id)
        return await self.repo.list_by_org(org_id, limit=limit, offset=offset)

    async def get(self, project_id: uuid.UUID, actor: User) -> Project:
        proj = await self.repo.get_by_id(project_id)
        if not proj:
            raise ProjectNotFound()
        return proj

    async def update(self, project_id: uuid.UUID, actor: User, **kwargs) -> Project:
        proj = await self.get(project_id, actor)
        return await self.repo.update(proj, **kwargs)

    async def delete(self, project_id: uuid.UUID, actor: User) -> None:
        proj = await self.get(project_id, actor)
        await self.repo.delete(proj)
