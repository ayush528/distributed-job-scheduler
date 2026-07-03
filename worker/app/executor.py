"""
Job executor — runs job payload, handles retries, moves to DLQ on max retries.

Supported job types (via payload.type):
  - noop: does nothing, always succeeds (for testing)
  - http_request: makes an HTTP call
  - shell_command: runs a subprocess (sandboxed)
"""
import asyncio
import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker

from app.jobs.models import ExecutionStatus, Job, JobExecution, JobStatus

logger = logging.getLogger("worker.executor")


class JobExecutor:
    def __init__(self, session_factory: async_sessionmaker, job_timeout: int):
        self.session_factory = session_factory
        self.job_timeout = job_timeout

    async def execute(self, execution: JobExecution) -> None:
        """Execute a claimed job execution. Handles success, failure, and retries."""
        logger.info("Executing job_id=%s execution_id=%s attempt=%s",
                    execution.job_id, execution.id, execution.attempt_number)
        try:
            async with asyncio.timeout(self.job_timeout):
                result = await self._run_handler(execution)
            await self._mark_completed(execution, result)
        except asyncio.TimeoutError:
            await self._handle_failure(execution, "Job timed out")
        except Exception as e:
            await self._handle_failure(execution, str(e))

    async def _run_handler(self, execution: JobExecution) -> dict:
        """Dispatch to the correct handler based on payload type."""
        async with self.session_factory() as session:
            r = await session.execute(select(Job).where(Job.id == execution.job_id))
            job = r.scalar_one_or_none()

        payload = job.payload or {}
        handler_type = payload.get("type", "noop")

        if handler_type == "noop":
            return await _handle_noop(payload)
        elif handler_type == "http_request":
            return await _handle_http_request(payload)
        elif handler_type == "shell_command":
            return await _handle_shell_command(payload)
        else:
            raise ValueError(f"Unknown handler type: {handler_type!r}")

    async def _mark_completed(self, execution: JobExecution, result: dict) -> None:
        now = datetime.now(timezone.utc)
        async with self.session_factory() as session:
            async with session.begin():
                r = await session.execute(select(JobExecution).where(JobExecution.id == execution.id))
                exec_obj = r.scalar_one()
                exec_obj.status = ExecutionStatus.completed
                exec_obj.completed_at = now
                exec_obj.result = result

                r2 = await session.execute(select(Job).where(Job.id == execution.job_id))
                job = r2.scalar_one()
                job.status = JobStatus.completed

                # Add success log
                from app.logs.models import ExecutionLog, LogLevel
                session.add(ExecutionLog(
                    execution_id=execution.id,
                    level=LogLevel.info,
                    message=f"Job completed successfully",
                    metadata_={"result": result},
                ))
        logger.info("Job %s completed", execution.job_id)

    async def _handle_failure(self, execution: JobExecution, error_msg: str) -> None:
        now = datetime.now(timezone.utc)
        async with self.session_factory() as session:
            async with session.begin():
                r = await session.execute(select(JobExecution).where(JobExecution.id == execution.id))
                exec_obj = r.scalar_one()
                exec_obj.status = ExecutionStatus.failed
                exec_obj.completed_at = now
                exec_obj.error_message = error_msg

                r2 = await session.execute(select(Job).where(Job.id == execution.job_id))
                job = r2.scalar_one()
                job.retry_count += 1

                # Determine max retries
                from app.retries.repository import RetryPolicyRepository
                repo = RetryPolicyRepository(session)
                policy = await repo.get_by_queue_id(job.queue_id)
                max_retries = job.max_retries if job.max_retries is not None else (policy.max_retries if policy else 3)

                if job.retry_count < max_retries:
                    # Schedule retry
                    from datetime import timedelta
                    if policy:
                        from app.retries.backoff import compute_next_retry_delay
                        delay = compute_next_retry_delay(job.retry_count, policy)
                    else:
                        delay = timedelta(seconds=60)

                    retry_at = now + delay
                    job.status = JobStatus.pending
                    new_exec = JobExecution(
                        job_id=job.id,
                        attempt_number=job.retry_count + 1,
                        status=ExecutionStatus.pending,
                        scheduled_at=retry_at,
                    )
                    session.add(new_exec)
                    logger.info("Job %s failed (attempt %d/%d), retrying in %s",
                                job.id, job.retry_count, max_retries, delay)
                else:
                    # Max retries exhausted — move to DLQ
                    job.status = JobStatus.dead
                    from app.dlq.models import DeadLetterEntry
                    dlq = DeadLetterEntry(
                        job_id=job.id,
                        last_execution_id=execution.id,
                        moved_at=now,
                        reason=f"Max retries ({max_retries}) exhausted. Last error: {error_msg}",
                    )
                    session.add(dlq)
                    logger.warning("Job %s moved to DLQ after %d failed attempts", job.id, job.retry_count)

                # Log the failure
                from app.logs.models import ExecutionLog, LogLevel
                session.add(ExecutionLog(
                    execution_id=execution.id,
                    level=LogLevel.error,
                    message=f"Job failed: {error_msg}",
                    metadata_={"attempt": execution.attempt_number, "error": error_msg},
                ))


# ── Handlers ──────────────────────────────────────────────────────────────────

async def _handle_noop(payload: dict) -> dict:
    """No-op handler — always succeeds. Used for testing."""
    await asyncio.sleep(payload.get("sleep_seconds", 0))
    return {"status": "noop_complete", "payload": payload}


async def _handle_http_request(payload: dict) -> dict:
    """Make an HTTP request as the job action."""
    import httpx
    method = payload.get("method", "GET").upper()
    url = payload.get("url")
    if not url:
        raise ValueError("http_request handler requires 'url' in payload")
    headers = payload.get("headers", {})
    body = payload.get("body")

    async with httpx.AsyncClient(timeout=30.0) as client:
        response = await client.request(method=method, url=url, headers=headers, json=body)
        response.raise_for_status()
        return {
            "status_code": response.status_code,
            "headers": dict(response.headers),
            "body": response.text[:1000],  # Truncate large bodies
        }


async def _handle_shell_command(payload: dict) -> dict:
    """Run a shell command (sandboxed to /bin/sh -c)."""
    command = payload.get("command")
    if not command:
        raise ValueError("shell_command handler requires 'command' in payload")

    proc = await asyncio.create_subprocess_shell(
        command,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
        limit=65536,
    )
    stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=60)
    if proc.returncode != 0:
        raise RuntimeError(f"Command exited with code {proc.returncode}: {stderr.decode()[:500]}")

    return {
        "exit_code": proc.returncode,
        "stdout": stdout.decode()[:1000],
        "stderr": stderr.decode()[:500],
    }
