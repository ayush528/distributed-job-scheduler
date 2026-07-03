"""
Job repository — DB queries for jobs and executions.
"""
import uuid
from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.jobs.models import ExecutionStatus, Job, JobExecution, JobStatus, JobType


class JobRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_id(self, job_id: uuid.UUID) -> Job | None:
        r = await self.db.execute(select(Job).where(Job.id == job_id))
        return r.scalar_one_or_none()

    async def list_by_queue(
        self,
        queue_id: uuid.UUID,
        status: JobStatus | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> tuple[list[Job], int]:
        q = select(Job).where(Job.queue_id == queue_id)
        count_q = select(func.count()).select_from(Job).where(Job.queue_id == queue_id)
        if status:
            q = q.where(Job.status == status)
            count_q = count_q.where(Job.status == status)
        total = (await self.db.execute(count_q)).scalar_one()
        items = list((await self.db.execute(q.offset(offset).limit(limit))).scalars().all())
        return items, total

    async def create(
        self,
        queue_id: uuid.UUID,
        name: str,
        job_type: JobType,
        payload: dict | None,
        priority: int,
        scheduled_at: datetime | None,
        cron_expression: str | None,
        timeout_seconds: int,
        max_retries: int | None,
    ) -> Job:
        # Determine initial status
        status = JobStatus.pending
        if job_type == JobType.delayed and scheduled_at and scheduled_at > datetime.utcnow().replace(tzinfo=scheduled_at.tzinfo):
            status = JobStatus.pending  # Scheduler will create execution when ready

        job = Job(
            queue_id=queue_id,
            name=name,
            job_type=job_type,
            payload=payload,
            priority=priority,
            status=status,
            scheduled_at=scheduled_at,
            cron_expression=cron_expression,
            timeout_seconds=timeout_seconds,
            max_retries=max_retries,
        )
        self.db.add(job)
        await self.db.flush()
        await self.db.refresh(job)
        return job

    async def update(self, job: Job, **kwargs) -> Job:
        for k, v in kwargs.items():
            setattr(job, k, v)
        await self.db.flush()
        await self.db.refresh(job)
        return job

    async def delete(self, job: Job) -> None:
        await self.db.delete(job)
        await self.db.flush()

    async def create_execution(self, job_id: uuid.UUID, attempt_number: int, scheduled_at: datetime | None = None) -> JobExecution:
        from datetime import timezone
        exec_scheduled_at = scheduled_at or datetime.now(timezone.utc)
        execution = JobExecution(
            job_id=job_id,
            attempt_number=attempt_number,
            status=ExecutionStatus.pending,
            scheduled_at=exec_scheduled_at,
        )
        self.db.add(execution)
        await self.db.flush()
        await self.db.refresh(execution)
        return execution

    async def get_execution_by_id(self, execution_id: uuid.UUID) -> JobExecution | None:
        r = await self.db.execute(select(JobExecution).where(JobExecution.id == execution_id))
        return r.scalar_one_or_none()

    async def list_executions_by_job(self, job_id: uuid.UUID) -> list[JobExecution]:
        r = await self.db.execute(
            select(JobExecution)
            .where(JobExecution.job_id == job_id)
            .order_by(JobExecution.attempt_number)
        )
        return list(r.scalars().all())
