"""
Queue router with pause/resume endpoints.
"""
import uuid

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.common.schemas import MessageResponse, PaginatedResponse
from app.db.session import get_db
from app.queues.schemas import QueueCreate, QueueResponse, QueueUpdate
from app.queues.service import QueueService
from app.users.models import User

router = APIRouter(tags=["Queues"])


@router.post("/projects/{project_id}/queues", response_model=QueueResponse, status_code=status.HTTP_201_CREATED)
async def create_queue(
    project_id: uuid.UUID,
    body: QueueCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QueueResponse:
    svc = QueueService(db)
    q = await svc.create(
        project_id=project_id,
        name=body.name,
        slug=body.slug,
        concurrency_limit=body.concurrency_limit,
        priority=body.priority,
        actor=current_user,
    )
    return QueueResponse.model_validate(q)


@router.get("/projects/{project_id}/queues", response_model=PaginatedResponse[QueueResponse])
async def list_queues(
    project_id: uuid.UUID,
    limit: int = Query(default=20, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    svc = QueueService(db)
    items, total = await svc.list_by_project(project_id, actor=current_user, limit=limit, offset=offset)
    return PaginatedResponse(
        items=[QueueResponse.model_validate(q) for q in items],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/queues/{queue_id}", response_model=QueueResponse)
async def get_queue(
    queue_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QueueResponse:
    svc = QueueService(db)
    q = await svc.get(queue_id, actor=current_user)
    return QueueResponse.model_validate(q)


@router.patch("/queues/{queue_id}", response_model=QueueResponse)
async def update_queue(
    queue_id: uuid.UUID,
    body: QueueUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QueueResponse:
    svc = QueueService(db)
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    q = await svc.update(queue_id, actor=current_user, **updates)
    return QueueResponse.model_validate(q)


@router.post("/queues/{queue_id}/pause", response_model=QueueResponse)
async def pause_queue(
    queue_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QueueResponse:
    svc = QueueService(db)
    q = await svc.pause(queue_id, actor=current_user)
    return QueueResponse.model_validate(q)


@router.post("/queues/{queue_id}/resume", response_model=QueueResponse)
async def resume_queue(
    queue_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QueueResponse:
    svc = QueueService(db)
    q = await svc.resume(queue_id, actor=current_user)
    return QueueResponse.model_validate(q)


@router.delete("/queues/{queue_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_queue(
    queue_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    svc = QueueService(db)
    await svc.delete(queue_id, actor=current_user)
