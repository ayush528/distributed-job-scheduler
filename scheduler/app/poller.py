"""
Scheduler poller — finds ready jobs and creates executions.

Responsibilities:
  1. Find pending jobs with scheduled_at <= now() → create job_executions
  2. Find cron jobs → compute next run → create execution if due
  3. Find timed-out running executions → reset to pending
  4. Never actually execute jobs — only transition states
"""
import asyncio
import logging
from datetime import datetime, timezone

from croniter import croniter
from sqlalchemy import and_, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.jobs.models import ExecutionStatus, Job, JobExecution, JobStatus, JobType

logger = logging.getLogger("scheduler.poller")


class SchedulerPoller:
    def __init__(self, session_factory: async_sessionmaker, poll_interval: float, cron_lookahead: int, batch_size: int = 100):
        self.session_factory = session_factory
        self.poll_interval = poll_interval
        self.cron_lookahead = cron_lookahead
        self.batch_size = batch_size

    async def run(self, stop_event: asyncio.Event) -> None:
        logger.info("Scheduler poller started (interval=%.1fs)", self.poll_interval)
        while not stop_event.is_set():
            try:
                await self._tick()
            except Exception:
                logger.exception("Error in scheduler tick")
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=self.poll_interval)
            except asyncio.TimeoutError:
                pass

    async def _tick(self) -> None:
        async with self.session_factory() as session:
            async with session.begin():
                await self._enqueue_ready_jobs(session)
                await self._enqueue_cron_jobs(session)
                await self._recover_timed_out(session)

    async def _enqueue_ready_jobs(self, session: AsyncSession) -> None:
        """Find delayed/scheduled jobs whose time has come and create executions."""
        now = datetime.now(timezone.utc)
        q = (
            select(Job)
            .where(
                and_(
                    Job.status == JobStatus.pending,
                    Job.job_type.in_([JobType.delayed, JobType.scheduled]),
                    Job.scheduled_at <= now,
                )
            )
            .limit(self.batch_size)
        )
        result = await session.execute(q)
        jobs = list(result.scalars().all())

        for job in jobs:
            # Check queue is not paused
            from app.queues.models import Queue
            queue_r = await session.execute(select(Queue).where(Queue.id == job.queue_id))
            queue = queue_r.scalar_one_or_none()
            if queue and queue.is_paused:
                continue

            # Create execution
            execution = JobExecution(
                job_id=job.id,
                attempt_number=job.retry_count + 1,
                status=ExecutionStatus.pending,
                scheduled_at=now,
            )
            session.add(execution)
            job.status = JobStatus.running  # Mark as running (execution will update on claim)
            logger.info("Enqueued execution for job %s (type=%s)", job.id, job.job_type)

    async def _enqueue_cron_jobs(self, session: AsyncSession) -> None:
        """Find cron jobs and create executions if they're due."""
        now = datetime.now(timezone.utc)
        q = select(Job).where(
            and_(
                Job.status == JobStatus.pending,
                Job.job_type == JobType.cron,
                Job.cron_expression != None,
            )
        ).limit(self.batch_size)
        result = await session.execute(q)
        jobs = list(result.scalars().all())

        for job in jobs:
            if not job.cron_expression:
                continue
            try:
                cron = croniter(job.cron_expression, now)
                next_run = cron.get_prev(datetime)
                # If next_run is within the last poll interval, it's due
                if (now - next_run).total_seconds() < self.poll_interval * 2:
                    from app.queues.models import Queue
                    queue_r = await session.execute(select(Queue).where(Queue.id == job.queue_id))
                    queue = queue_r.scalar_one_or_none()
                    if queue and queue.is_paused:
                        continue
                    execution = JobExecution(
                        job_id=job.id,
                        attempt_number=1,
                        status=ExecutionStatus.pending,
                        scheduled_at=now,
                    )
                    session.add(execution)
                    logger.info("Enqueued cron execution for job %s", job.id)
            except Exception:
                logger.exception("Error processing cron job %s", job.id)

    async def _recover_timed_out(self, session: AsyncSession) -> None:
        """Find executions that timed out (no heartbeat) and reset them."""
        from datetime import timedelta
        from app.workers.models import Worker
        
        now = datetime.now(timezone.utc)
        heartbeat_timeout = timedelta(seconds=60)
        
        # Find running executions with no recent heartbeat
        q = (
            select(JobExecution)
            .where(
                and_(
                    JobExecution.status == ExecutionStatus.running,
                    JobExecution.last_heartbeat_at < now - heartbeat_timeout,
                )
            )
            .limit(50)
        )
        result = await session.execute(q)
        stale = list(result.scalars().all())
        
        for execution in stale:
            execution.status = ExecutionStatus.timed_out
            execution.error_message = "Worker heartbeat timeout — execution reset to pending"
            # Reset job to pending for retry
            job_r = await session.execute(select(Job).where(Job.id == execution.job_id))
            job = job_r.scalar_one_or_none()
            if job and job.status == JobStatus.running:
                job.status = JobStatus.pending
                logger.warning("Reset timed-out execution %s for job %s", execution.id, job.id)
