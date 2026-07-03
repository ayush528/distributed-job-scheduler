"""
Execution log repository.
"""
import uuid

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.logs.models import ExecutionLog, LogLevel


class ExecutionLogRepository:
    def __init__(self, db: AsyncSession) -> None:
        self.db = db

    async def list_by_execution(
        self,
        execution_id: uuid.UUID,
        level: LogLevel | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ExecutionLog], int]:
        q = select(ExecutionLog).where(ExecutionLog.execution_id == execution_id)
        count_q = select(func.count()).select_from(ExecutionLog).where(ExecutionLog.execution_id == execution_id)
        if level:
            q = q.where(ExecutionLog.level == level)
            count_q = count_q.where(ExecutionLog.level == level)
        total = (await self.db.execute(count_q)).scalar_one()
        items = list((await self.db.execute(q.order_by(ExecutionLog.logged_at).offset(offset).limit(limit))).scalars().all())
        return items, total

    async def create(self, execution_id: uuid.UUID, level: LogLevel, message: str, metadata: dict | None = None) -> ExecutionLog:
        log = ExecutionLog(execution_id=execution_id, level=level, message=message, metadata_=metadata)
        self.db.add(log)
        await self.db.flush()
        await self.db.refresh(log)
        return log
