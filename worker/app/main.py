"""
Worker service entry point — full implementation.

The worker:
1. Registers itself in the DB with a unique ID
2. Polls the job_executions table (atomically claims with SKIP LOCKED)
3. Executes claimed jobs via the executor
4. Sends periodic heartbeats to indicate liveness
5. Handles graceful shutdown on SIGTERM
"""
import asyncio
import logging
import os
import signal
import socket
import sys
import uuid

from sqlalchemy import update
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import settings
from app.executor import JobExecutor
from app.heartbeat import HeartbeatSender
from app.poller import WorkerPoller

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("worker")

_shutdown_event = asyncio.Event()


def _handle_signal(sig):
    logger.info("Received signal %s — initiating graceful shutdown.", sig.name)
    _shutdown_event.set()


async def register_worker(session_factory, worker_id: uuid.UUID) -> None:
    """Register this worker instance in the database."""
    from app.workers.models import Worker, WorkerStatus
    async with session_factory() as session:
        async with session.begin():
            worker = Worker(
                id=worker_id,
                hostname=socket.gethostname(),
                pid=os.getpid(),
                status=WorkerStatus.idle,
                queues=settings.queue_list,
                max_concurrency=settings.WORKER_MAX_CONCURRENCY,
                current_jobs=0,
            )
            session.add(worker)
    logger.info("Registered worker %s", worker_id)


async def deregister_worker(session_factory, worker_id: uuid.UUID) -> None:
    """Mark worker as dead on shutdown."""
    from app.workers.models import Worker, WorkerStatus
    async with session_factory() as session:
        async with session.begin():
            await session.execute(
                update(Worker).where(Worker.id == worker_id).values(status=WorkerStatus.dead)
            )
    logger.info("Worker %s marked as dead", worker_id)


async def main() -> None:
    # Generate unique worker ID (or use env var for reproducibility)
    worker_id_str = settings.WORKER_ID or str(uuid.uuid4())
    worker_id = uuid.UUID(worker_id_str)

    logger.info(
        "Worker starting | id=%s | queues=%s | concurrency=%d",
        worker_id,
        settings.WORKER_QUEUES,
        settings.WORKER_MAX_CONCURRENCY,
    )

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, lambda s=sig: _handle_signal(s))

    # Build async engine
    async_url = settings.DATABASE_URL
    if async_url.startswith("postgresql://"):
        async_url = async_url.replace("postgresql://", "postgresql+psycopg://", 1)

    engine = create_async_engine(async_url, echo=False)
    session_factory = async_sessionmaker(engine, expire_on_commit=False)

    # Need to import shared models so SQLAlchemy knows about them
    # (the worker shares the same schema as backend)
    import sys
    import os
    # Add backend to path for model imports
    backend_path = os.path.join(os.path.dirname(__file__), "../../../backend")
    if os.path.exists(backend_path):
        sys.path.insert(0, os.path.abspath(backend_path))

    try:
        await register_worker(session_factory, worker_id)

        executor = JobExecutor(
            session_factory=session_factory,
            job_timeout=settings.WORKER_JOB_TIMEOUT_SECONDS,
        )
        poller = WorkerPoller(
            session_factory=session_factory,
            worker_id=worker_id,
            queue_list=settings.queue_list,
            max_concurrency=settings.WORKER_MAX_CONCURRENCY,
            poll_interval=settings.WORKER_POLL_INTERVAL_SECONDS,
            executor=executor,
        )
        heartbeat = HeartbeatSender(
            session_factory=session_factory,
            worker_id=worker_id,
            interval=settings.WORKER_HEARTBEAT_INTERVAL_SECONDS,
        )

        await asyncio.gather(
            poller.run(_shutdown_event),
            heartbeat.run(_shutdown_event),
        )
    finally:
        await deregister_worker(session_factory, worker_id)
        await engine.dispose()
        logger.info("Worker shut down cleanly.")


if __name__ == "__main__":
    asyncio.run(main())
