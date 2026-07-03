"""
DLQ router — view entries, requeue, and discard.
"""
import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.common.schemas import MessageResponse, PaginatedResponse
from app.core.exceptions import DLQEntryNotFound
from app.db.session import get_db
from app.dlq.repository import DLQRepository
from app.dlq.schemas import DLQEntryResponse
from app.jobs.models import JobStatus
from app.jobs.repository import JobRepository
from app.users.models import User

router = APIRouter(tags=["Dead Letter Queue"])


@router.get("/projects/{project_id}/dlq", response_model=PaginatedResponse[DLQEntryResponse])
async def list_dlq(
    project_id: uuid.UUID,
    limit: int = Query(default=20, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    repo = DLQRepository(db)
    items, total = await repo.list_by_project(project_id, limit=limit, offset=offset)
    return PaginatedResponse(
        items=[DLQEntryResponse.model_validate(e) for e in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/dlq/{entry_id}", response_model=DLQEntryResponse)
async def get_dlq_entry(
    entry_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DLQEntryResponse:
    repo = DLQRepository(db)
    entry = await repo.get_by_id(entry_id)
    if not entry:
        raise DLQEntryNotFound()
    return DLQEntryResponse.model_validate(entry)


@router.post("/dlq/{entry_id}/requeue", response_model=DLQEntryResponse)
async def requeue_dlq_entry(
    entry_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> DLQEntryResponse:
    """Reset job to pending and create a new execution."""
    dlq_repo = DLQRepository(db)
    job_repo = JobRepository(db)

    entry = await dlq_repo.get_by_id(entry_id)
    if not entry:
        raise DLQEntryNotFound()

    # Reset job status to pending
    job = await job_repo.get_by_id(entry.job_id)
    if job:
        job.status = JobStatus.pending
        job.retry_count = 0
        await db.flush()
        # Create new execution
        await job_repo.create_execution(job_id=job.id, attempt_number=job.retry_count + 1)

    entry = await dlq_repo.mark_requeued(entry)
    return DLQEntryResponse.model_validate(entry)


@router.delete("/dlq/{entry_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dlq_entry(
    entry_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    repo = DLQRepository(db)
    entry = await repo.get_by_id(entry_id)
    if not entry:
        raise DLQEntryNotFound()
    await repo.delete(entry)
