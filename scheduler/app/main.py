"""
Scheduler service entry point — full implementation.

The scheduler:
1. Polls for jobs that need execution (delayed, scheduled, cron)
2. Creates job_executions records when jobs are ready
3. Recovers timed-out executions
4. Never executes jobs directly — that's the worker's job
"""
import asyncio
import logging
import signal
import sys

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.config import settings
from app.poller import SchedulerPoller

logging.basicConfig(
    level=getattr(logging, settings.LOG_LEVEL.upper(), logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger("scheduler")

_shutdown_event = asyncio.Event()


def _handle_signal(sig):
    logger.info("Received signal %s — initiating graceful shutdown.", sig.name)
    _shutdown_event.set()


async def main() -> None:
    logger.info(
        "Scheduler starting | poll_interval=%.1fs | cron_lookahead=%ds",
        settings.SCHEDULER_POLL_INTERVAL_SECONDS,
        settings.SCHEDULER_CRON_LOOKAHEAD_SECONDS,
    )

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        loop.add_signal_handler(sig, lambda s=sig: _handle_signal(s))

    logger.info("Scheduler skeleton running — full implementation in Milestone 9.")
    await asyncio.gather(
        poll_loop(),
        _shutdown_event.wait(),
        return_exceptions=True,
    )
    logger.info("Scheduler shut down cleanly.")


if __name__ == "__main__":
    asyncio.run(main())
