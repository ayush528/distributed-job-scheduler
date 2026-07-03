"""
Queue repository.
"""
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.queues.models import Queue


class QueueRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, queue_id: uuid.UUID) -> Queue | None:
        r = await self.db.execute(select(Queue).where(Queue.id == queue_id))
        return r.scalar_one_or_none()

    async def get_by_project_and_slug(self, project_id: uuid.UUID, slug: str) -> Queue | None:
        r = await self.db.execute(
            select(Queue).where(Queue.project_id == project_id, Queue.slug == slug)
        )
        return r.scalar_one_or_none()

    async def list_by_project(self, project_id: uuid.UUID, limit: int = 20, offset: int = 0) -> tuple[list[Queue], int]:
        count_r = await self.db.execute(
            select(func.count()).select_from(Queue).where(Queue.project_id == project_id)
        )
        total = count_r.scalar_one()
        r = await self.db.execute(
            select(Queue).where(Queue.project_id == project_id).offset(offset).limit(limit)
        )
        return list(r.scalars().all()), total

    async def create(self, project_id: uuid.UUID, name: str, slug: str, concurrency_limit: int = 10, priority: int = 0) -> Queue:
        q = Queue(project_id=project_id, name=name, slug=slug, concurrency_limit=concurrency_limit, priority=priority)
        self.db.add(q)
        await self.db.flush()
        await self.db.refresh(q)
        return q

    async def update(self, queue: Queue, **kwargs) -> Queue:
        for k, v in kwargs.items():
            setattr(queue, k, v)
        await self.db.flush()
        await self.db.refresh(queue)
        return queue

    async def delete(self, queue: Queue) -> None:
        await self.db.delete(queue)
        await self.db.flush()
