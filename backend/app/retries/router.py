"""
Retry policy service and router.
"""
import uuid

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.core.exceptions import QueueNotFound, RetryPolicyNotFound
from app.db.session import get_db
from app.queues.repository import QueueRepository
from app.retries.repository import RetryPolicyRepository
from app.retries.schemas import RetryPolicyCreate, RetryPolicyResponse
from app.users.models import User

router = APIRouter(tags=["Retry Policies"])


async def _get_queue_or_404(queue_id: uuid.UUID, db: AsyncSession):
    repo = QueueRepository(db)
    q = await repo.get_by_id(queue_id)
    if not q:
        raise QueueNotFound()
    return q


@router.put("/queues/{queue_id}/retry-policy", response_model=RetryPolicyResponse)
async def upsert_retry_policy(
    queue_id: uuid.UUID,
    body: RetryPolicyCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RetryPolicyResponse:
    await _get_queue_or_404(queue_id, db)
    repo = RetryPolicyRepository(db)
    policy = await repo.upsert(
        queue_id=queue_id,
        max_retries=body.max_retries,
        backoff_type=body.backoff_type,
        base_delay_seconds=body.base_delay_seconds,
        max_delay_seconds=body.max_delay_seconds,
    )
    return RetryPolicyResponse.model_validate(policy)


@router.get("/queues/{queue_id}/retry-policy", response_model=RetryPolicyResponse)
async def get_retry_policy(
    queue_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> RetryPolicyResponse:
    await _get_queue_or_404(queue_id, db)
    repo = RetryPolicyRepository(db)
    policy = await repo.get_by_queue_id(queue_id)
    if not policy:
        raise RetryPolicyNotFound()
    return RetryPolicyResponse.model_validate(policy)


@router.delete("/queues/{queue_id}/retry-policy", status_code=status.HTTP_204_NO_CONTENT)
async def delete_retry_policy(
    queue_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> None:
    await _get_queue_or_404(queue_id, db)
    repo = RetryPolicyRepository(db)
    deleted = await repo.delete_by_queue_id(queue_id)
    if not deleted:
        raise RetryPolicyNotFound()
