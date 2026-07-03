"""
Worker poller — atomically claims job executions using SELECT FOR UPDATE SKIP LOCKED.

This is the gold standard for distributed job queue claiming:
  - No application-level locking needed
  - Two workers competing for the same job: one wins, one skips (no blocking)
  - Zero duplicate executions guaranteed by PostgreSQL
"""
import asyncio
import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import and_, select, update
from sqlalchemy.orm import Session

from app.jobs.models import ExecutionStatus, Job, JobExecution, JobStatus
from app.queues.models import Queue
from app.workers.models import Worker, WorkerStatus

logger = logging.getLogger("worker.poller")


class WorkerPoller:
    def __init__(
        self,
        session_factory,
        worker_id: uuid.UUID,
        queue_list: list[str] | None,
        max_concurrency: int,
        poll_interval: float,
        executor,
    ):
        self.session_factory = session_factory
        self.worker_id = worker_id
        self.queue_list = queue_list  # None means all queues
        self.max_concurrency = max_concurrency
        self.poll_interval = poll_interval
        self.executor = executor
        self._active_count = 0

    async def run(self, stop_event: asyncio.Event) -> None:
        logger.info("Worker poller started")
        while not stop_event.is_set():
            try:
                if self._active_count < self.max_concurrency:
                    claimed = await self._claim_one()
                    if claimed:
                        self._active_count += 1
                        asyncio.ensure_future(self._execute_and_release(claimed))
                        continue
            except Exception:
                logger.exception("Error in poll cycle")
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=self.poll_interval)
            except asyncio.TimeoutError:
                pass

    async def _claim_one(self) -> JobExecution | None:
        """
        Atomically claim one pending execution using SELECT FOR UPDATE SKIP LOCKED.
        Returns the claimed execution or None if nothing is available.
        """
        from sqlalchemy.dialects.postgresql import insert

        async with self.session_factory() as session:
            async with session.begin():
                # Build the base query
                q = (
                    select(JobExecution)
                    .join(Job, JobExecution.job_id == Job.id)
                    .join(Queue, Job.queue_id == Queue.id)
                    .where(
                        and_(
                            JobExecution.status == ExecutionStatus.pending,
                            Queue.is_paused == False,
                        )
                    )
                    .order_by(Job.priority.desc(), JobExecution.scheduled_at.asc())
                    .limit(1)
                    .with_for_update(skip_locked=True)
                )

                if self.queue_list:
                    q = q.where(Queue.slug.in_(self.queue_list))

                result = await session.execute(q)
                execution = result.scalar_one_or_none()

                if not execution:
                    return None

                # Atomically mark as claimed
                now = datetime.now(timezone.utc)
                execution.status = ExecutionStatus.running
                execution.worker_id = self.worker_id
                execution.claimed_at = now
                execution.started_at = now
                execution.last_heartbeat_at = now

                # Update worker current_jobs count
                await session.execute(
                    update(Worker)
                    .where(Worker.id == self.worker_id)
                    .values(current_jobs=Worker.current_jobs + 1, status=WorkerStatus.busy)
                )

                await session.flush()
                # Refresh to get updated state
                await session.refresh(execution)
                # Expunge so we can use outside session
                session.expunge(execution)
                return execution

    async def _execute_and_release(self, execution: JobExecution) -> None:
        try:
            await self.executor.execute(execution)
        except Exception:
            logger.exception("Unexpected error executing job %s", execution.job_id)
        finally:
            self._active_count -= 1
            await self._update_worker_count(-1)

    async def _update_worker_count(self, delta: int) -> None:
        async with self.session_factory() as session:
            async with session.begin():
                await session.execute(
                    update(Worker)
                    .where(Worker.id == self.worker_id)
                    .values(current_jobs=Worker.current_jobs + delta)
                )
