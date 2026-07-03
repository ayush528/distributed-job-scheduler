"""
Job service — state machine, lifecycle management.
"""
import uuid
from datetime import datetime, timezone

from croniter import croniter
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    Conflict,
    InvalidCronExpression,
    InvalidStateTransition,
    JobNotFound,
    QueueNotFound,
)
from app.jobs.models import Job, JobStatus, JobType
from app.jobs.repository import JobRepository
from app.queues.repository import QueueRepository
from app.users.models import User

# Valid state transitions
_TRANSITIONS = {
    JobStatus.draft: {JobStatus.pending, JobStatus.cancelled},
    JobStatus.pending: {JobStatus.running, JobStatus.cancelled},
    JobStatus.running: {JobStatus.completed, JobStatus.failed, JobStatus.cancelled},
    JobStatus.failed: {JobStatus.pending},  # retry
    JobStatus.completed: set(),
    JobStatus.cancelled: set(),
    JobStatus.dead: set(),
}


class JobService:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db
        self.repo = JobRepository(db)
        self.queue_repo = QueueRepository(db)

    async def _get_queue_or_404(self, queue_id: uuid.UUID):
        q = await self.queue_repo.get_by_id(queue_id)
        if not q:
            raise QueueNotFound()
        return q

    def _validate_cron(self, expr: str) -> None:
        try:
            croniter(expr)
        except (ValueError, KeyError) as e:
            raise InvalidCronExpression(f"Invalid cron expression: {e}") from e

    def _validate_transition(self, current: JobStatus, target: JobStatus) -> None:
        allowed = _TRANSITIONS.get(current, set())
        if target not in allowed:
            raise InvalidStateTransition(
                f"Cannot transition from '{current}' to '{target}'. Allowed: {[s.value for s in allowed]}"
            )

    async def create(
        self,
        queue_id: uuid.UUID,
        actor: User,
        **kwargs,
    ) -> Job:
        await self._get_queue_or_404(queue_id)
        if kwargs.get("cron_expression"):
            self._validate_cron(kwargs["cron_expression"])
        job = await self.repo.create(queue_id=queue_id, **kwargs)
        # For immediate jobs, create execution immediately
        if job.job_type == JobType.immediate:
            await self.repo.create_execution(job_id=job.id, attempt_number=1)
        return job

    async def get(self, job_id: uuid.UUID, actor: User) -> Job:
        job = await self.repo.get_by_id(job_id)
        if not job:
            raise JobNotFound()
        return job

    async def list_by_queue(self, queue_id: uuid.UUID, actor: User, status=None, limit: int = 20, offset: int = 0):
        await self._get_queue_or_404(queue_id)
        return await self.repo.list_by_queue(queue_id, status=status, limit=limit, offset=offset)

    async def update(self, job_id: uuid.UUID, actor: User, **kwargs) -> Job:
        job = await self.get(job_id, actor)
        if job.status not in (JobStatus.draft, JobStatus.pending):
            raise InvalidStateTransition("Can only update jobs in draft or pending status.")
        return await self.repo.update(job, **kwargs)

    async def cancel(self, job_id: uuid.UUID, actor: User) -> Job:
        job = await self.get(job_id, actor)
        self._validate_transition(job.status, JobStatus.cancelled)
        return await self.repo.update(job, status=JobStatus.cancelled)

    async def delete(self, job_id: uuid.UUID, actor: User) -> None:
        job = await self.get(job_id, actor)
        if job.status == JobStatus.running:
            raise InvalidStateTransition("Cannot delete a running job.")
        await self.repo.delete(job)
