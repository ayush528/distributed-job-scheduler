"""
Execution logs router.
"""
import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.common.schemas import PaginatedResponse
from app.core.exceptions import ExecutionNotFound, JobNotFound
from app.db.session import get_db
from app.jobs.repository import JobRepository
from app.logs.models import LogLevel
from app.logs.repository import ExecutionLogRepository
from app.logs.schemas import ExecutionLogResponse
from app.users.models import User

router = APIRouter(tags=["Execution Logs"])


@router.get("/executions/{execution_id}/logs", response_model=PaginatedResponse[ExecutionLogResponse])
async def list_execution_logs(
    execution_id: uuid.UUID,
    level: LogLevel | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    job_repo = JobRepository(db)
    exec_obj = await job_repo.get_execution_by_id(execution_id)
    if not exec_obj:
        raise ExecutionNotFound()

    repo = ExecutionLogRepository(db)
    items, total = await repo.list_by_execution(execution_id, level=level, limit=limit, offset=offset)
    return PaginatedResponse(
        items=[ExecutionLogResponse.model_validate(log) for log in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/jobs/{job_id}/executions", response_model=list[dict])
async def list_job_executions(
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[dict]:
    job_repo = JobRepository(db)
    job = await job_repo.get_by_id(job_id)
    if not job:
        raise JobNotFound()

    executions = await job_repo.list_executions_by_job(job_id)
    return [
        {
            "id": str(e.id),
            "job_id": str(e.job_id),
            "worker_id": str(e.worker_id) if e.worker_id else None,
            "attempt_number": e.attempt_number,
            "status": e.status.value,
            "scheduled_at": e.scheduled_at.isoformat() if e.scheduled_at else None,
            "claimed_at": e.claimed_at.isoformat() if e.claimed_at else None,
            "started_at": e.started_at.isoformat() if e.started_at else None,
            "completed_at": e.completed_at.isoformat() if e.completed_at else None,
            "error_message": e.error_message,
            "result": e.result,
        }
        for e in executions
    ]
