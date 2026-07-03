"""
Jobs router — CRUD + lifecycle (cancel).
"""
import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.common.schemas import MessageResponse, PaginatedResponse
from app.db.session import get_db
from app.jobs.models import JobStatus
from app.jobs.schemas import JobCreate, JobResponse, JobUpdate
from app.jobs.service import JobService
from app.users.models import User

router = APIRouter(tags=["Jobs"])


@router.post("/queues/{queue_id}/jobs", response_model=JobResponse, status_code=status.HTTP_201_CREATED)
async def create_job(
    queue_id: uuid.UUID,
    body: JobCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JobResponse:
    svc = JobService(db)
    job = await svc.create(
        queue_id=queue_id,
        actor=current_user,
        name=body.name,
        job_type=body.job_type,
        payload=body.payload,
        priority=body.priority,
        scheduled_at=body.scheduled_at,
        cron_expression=body.cron_expression,
        timeout_seconds=body.timeout_seconds,
        max_retries=body.max_retries,
    )
    return JobResponse.model_validate(job)


@router.get("/queues/{queue_id}/jobs", response_model=PaginatedResponse[JobResponse])
async def list_jobs(
    queue_id: uuid.UUID,
    status: JobStatus | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = JobService(db)
    items, total = await svc.list_by_queue(queue_id, actor=current_user, status=status, limit=limit, offset=offset)
    return PaginatedResponse(
        items=[JobResponse.model_validate(j) for j in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/jobs/{job_id}", response_model=JobResponse)
async def get_job(
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JobResponse:
    svc = JobService(db)
    job = await svc.get(job_id, actor=current_user)
    return JobResponse.model_validate(job)


@router.patch("/jobs/{job_id}", response_model=JobResponse)
async def update_job(
    job_id: uuid.UUID,
    body: JobUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JobResponse:
    svc = JobService(db)
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    job = await svc.update(job_id, actor=current_user, **updates)
    return JobResponse.model_validate(job)


@router.post("/jobs/{job_id}/cancel", response_model=JobResponse)
async def cancel_job(
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> JobResponse:
    svc = JobService(db)
    job = await svc.cancel(job_id, actor=current_user)
    return JobResponse.model_validate(job)


@router.delete("/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_job(
    job_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    svc = JobService(db)
    await svc.delete(job_id, actor=current_user)
