"""
Worker heartbeat — updates last_heartbeat_at for the worker and running executions.
"""
import asyncio
import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import update
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.workers.models import Worker

logger = logging.getLogger("worker.heartbeat")


class HeartbeatSender:
    def __init__(self, session_factory: async_sessionmaker, worker_id: uuid.UUID, interval: float):
        self.session_factory = session_factory
        self.worker_id = worker_id
        self.interval = interval

    async def run(self, stop_event: asyncio.Event) -> None:
        logger.info("Heartbeat started (interval=%.1fs)", self.interval)
        while not stop_event.is_set():
            try:
                await self._send()
            except Exception:
                logger.exception("Heartbeat failed")
            try:
                await asyncio.wait_for(stop_event.wait(), timeout=self.interval)
            except asyncio.TimeoutError:
                pass

    async def _send(self) -> None:
        now = datetime.now(timezone.utc)
        async with self.session_factory() as session:
            async with session.begin():
                await session.execute(
                    update(Worker)
                    .where(Worker.id == self.worker_id)
                    .values(last_heartbeat_at=now)
                )
                # Also update heartbeat on all running executions by this worker
                from app.jobs.models import JobExecution, ExecutionStatus
                await session.execute(
                    update(JobExecution)
                    .where(
                        JobExecution.worker_id == self.worker_id,
                        JobExecution.status == ExecutionStatus.running,
                    )
                    .values(last_heartbeat_at=now)
                )
        logger.debug("Heartbeat sent at %s", now.isoformat())
