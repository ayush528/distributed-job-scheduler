"""
Retry policy repository.
"""
import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.retries.models import BackoffType, RetryPolicy


class RetryPolicyRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def get_by_queue_id(self, queue_id: uuid.UUID) -> RetryPolicy | None:
        r = await self.db.execute(select(RetryPolicy).where(RetryPolicy.queue_id == queue_id))
        return r.scalar_one_or_none()

    async def upsert(self, queue_id: uuid.UUID, max_retries: int, backoff_type: BackoffType, base_delay_seconds: int, max_delay_seconds: int) -> RetryPolicy:
        existing = await self.get_by_queue_id(queue_id)
        if existing:
            existing.max_retries = max_retries
            existing.backoff_type = backoff_type
            existing.base_delay_seconds = base_delay_seconds
            existing.max_delay_seconds = max_delay_seconds
            await self.db.flush()
            await self.db.refresh(existing)
            return existing
        policy = RetryPolicy(
            queue_id=queue_id,
            max_retries=max_retries,
            backoff_type=backoff_type,
            base_delay_seconds=base_delay_seconds,
            max_delay_seconds=max_delay_seconds,
        )
        self.db.add(policy)
        await self.db.flush()
        await self.db.refresh(policy)
        return policy

    async def delete_by_queue_id(self, queue_id: uuid.UUID) -> bool:
        policy = await self.get_by_queue_id(queue_id)
        if not policy:
            return False
        await self.db.delete(policy)
        await self.db.flush()
        return True
