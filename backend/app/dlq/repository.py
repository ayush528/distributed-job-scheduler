"""
DLQ repository.
"""
import uuid
from datetime import datetime, timezone

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.dlq.models import DeadLetterEntry
from app.jobs.models import Job, JobExecution


class DLQRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, entry_id: uuid.UUID) -> DeadLetterEntry | None:
        r = await self.db.execute(select(DeadLetterEntry).where(DeadLetterEntry.id == entry_id))
        return r.scalar_one_or_none()

    async def get_by_job_id(self, job_id: uuid.UUID) -> DeadLetterEntry | None:
        r = await self.db.execute(select(DeadLetterEntry).where(DeadLetterEntry.job_id == job_id))
        return r.scalar_one_or_none()

    async def list_by_project(self, project_id: uuid.UUID, limit: int = 20, offset: int = 0) -> tuple[list[DeadLetterEntry], int]:
        from app.queues.models import Queue
        from app.jobs.models import Job
        
        # Join through jobs → queues to filter by project
        q = (
            select(DeadLetterEntry)
            .join(Job, DeadLetterEntry.job_id == Job.id)
            .join(Queue, Job.queue_id == Queue.id)
            .where(Queue.project_id == project_id)
        )
        count_q = (
            select(func.count())
            .select_from(DeadLetterEntry)
            .join(Job, DeadLetterEntry.job_id == Job.id)
            .join(Queue, Job.queue_id == Queue.id)
            .where(Queue.project_id == project_id)
        )
        total = (await self.db.execute(count_q)).scalar_one()
        items = list((await self.db.execute(q.offset(offset).limit(limit))).scalars().all())
        return items, total

    async def create(self, job_id: uuid.UUID, last_execution_id: uuid.UUID, reason: str | None = None) -> DeadLetterEntry:
        entry = DeadLetterEntry(
            job_id=job_id,
            last_execution_id=last_execution_id,
            moved_at=datetime.now(timezone.utc),
            reason=reason,
        )
        self.db.add(entry)
        await self.db.flush()
        await self.db.refresh(entry)
        return entry

    async def mark_requeued(self, entry: DeadLetterEntry) -> DeadLetterEntry:
        entry.requeued_at = datetime.now(timezone.utc)
        await self.db.flush()
        await self.db.refresh(entry)
        return entry

    async def delete(self, entry: DeadLetterEntry) -> None:
        await self.db.delete(entry)
        await self.db.flush()
