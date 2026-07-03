"""
Queue service — pause/resume, concurrency management.
"""
import uuid

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import Conflict, ProjectNotFound, QueueNotFound
from app.projects.repository import ProjectRepository
from app.queues.models import Queue
from app.queues.repository import QueueRepository
from app.users.models import User


class QueueService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = QueueRepository(db)
        self.proj_repo = ProjectRepository(db)

    async def _get_project_or_404(self, project_id: uuid.UUID):
        proj = await self.proj_repo.get_by_id(project_id)
        if not proj:
            raise ProjectNotFound()
        return proj

    async def create(self, project_id: uuid.UUID, name: str, slug: str, concurrency_limit: int, priority: int, actor: User) -> Queue:
        await self._get_project_or_404(project_id)
        if await self.repo.get_by_project_and_slug(project_id, slug):
            raise Conflict(f"Queue with slug '{slug}' already exists in this project.")
        return await self.repo.create(project_id=project_id, name=name, slug=slug, concurrency_limit=concurrency_limit, priority=priority)

    async def list_by_project(self, project_id: uuid.UUID, actor: User, limit: int = 20, offset: int = 0):
        await self._get_project_or_404(project_id)
        return await self.repo.list_by_project(project_id, limit=limit, offset=offset)

    async def get(self, queue_id: uuid.UUID, actor: User) -> Queue:
        q = await self.repo.get_by_id(queue_id)
        if not q:
            raise QueueNotFound()
        return q

    async def update(self, queue_id: uuid.UUID, actor: User, **kwargs) -> Queue:
        q = await self.get(queue_id, actor)
        return await self.repo.update(q, **kwargs)

    async def pause(self, queue_id: uuid.UUID, actor: User) -> Queue:
        q = await self.get(queue_id, actor)
        return await self.repo.update(q, is_paused=True)

    async def resume(self, queue_id: uuid.UUID, actor: User) -> Queue:
        q = await self.get(queue_id, actor)
        return await self.repo.update(q, is_paused=False)

    async def delete(self, queue_id: uuid.UUID, actor: User) -> None:
        q = await self.get(queue_id, actor)
        await self.repo.delete(q)
