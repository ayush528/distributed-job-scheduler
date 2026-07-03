"""
Metrics router — dashboard-ready computed stats.
"""
import uuid

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.dependencies import get_current_user
from app.db.session import get_db
from app.jobs.models import Job, JobStatus
from app.metrics.schemas import ProjectMetrics, QueueMetrics, WorkerMetrics
from app.queues.models import Queue
from app.users.models import User
from app.workers.models import Worker, WorkerStatus

router = APIRouter(prefix="/metrics", tags=["Metrics"])


@router.get("/projects/{project_id}", response_model=ProjectMetrics)
async def project_metrics(
    project_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ProjectMetrics:
    # Get all queues for this project
    queues_r = await db.execute(select(Queue).where(Queue.project_id == project_id))
    queues = list(queues_r.scalars().all())

    queue_metrics_list = []
    total_by_status: dict[str, int] = {s.value: 0 for s in JobStatus}

    for q in queues:
        counts: dict[str, int] = {}
        for status in JobStatus:
            count_r = await db.execute(
                select(func.count()).select_from(Job).where(Job.queue_id == q.id, Job.status == status)
            )
            counts[status.value] = count_r.scalar_one()
            total_by_status[status.value] += counts[status.value]

        queue_metrics_list.append(QueueMetrics(
            queue_id=str(q.id),
            queue_slug=q.slug,
            pending=counts.get("pending", 0),
            running=counts.get("running", 0),
            completed=counts.get("completed", 0),
            failed=counts.get("failed", 0),
            dead=counts.get("dead", 0),
            total=sum(counts.values()),
        ))

    return ProjectMetrics(
        project_id=str(project_id),
        queues=queue_metrics_list,
        total_jobs=sum(total_by_status.values()),
        pending=total_by_status.get("pending", 0),
        running=total_by_status.get("running", 0),
        completed=total_by_status.get("completed", 0),
        failed=total_by_status.get("failed", 0),
        dead=total_by_status.get("dead", 0),
    )


@router.get("/queues/{queue_id}", response_model=QueueMetrics)
async def queue_metrics(
    queue_id: uuid.UUID,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QueueMetrics:
    q_r = await db.execute(select(Queue).where(Queue.id == queue_id))
    q = q_r.scalar_one_or_none()
    if not q:
        from app.core.exceptions import QueueNotFound
        raise QueueNotFound()

    counts: dict[str, int] = {}
    for status in JobStatus:
        count_r = await db.execute(
            select(func.count()).select_from(Job).where(Job.queue_id == q.id, Job.status == status)
        )
        counts[status.value] = count_r.scalar_one()

    return QueueMetrics(
        queue_id=str(q.id),
        queue_slug=q.slug,
        pending=counts.get("pending", 0),
        running=counts.get("running", 0),
        completed=counts.get("completed", 0),
        failed=counts.get("failed", 0),
        dead=counts.get("dead", 0),
        total=sum(counts.values()),
    )


@router.get("/workers", response_model=WorkerMetrics)
async def worker_metrics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> WorkerMetrics:
    total_r = await db.execute(select(func.count()).select_from(Worker))
    total = total_r.scalar_one()

    idle_r = await db.execute(select(func.count()).select_from(Worker).where(Worker.status == WorkerStatus.idle))
    busy_r = await db.execute(select(func.count()).select_from(Worker).where(Worker.status == WorkerStatus.busy))
    dead_r = await db.execute(select(func.count()).select_from(Worker).where(Worker.status == WorkerStatus.dead))
    running_r = await db.execute(select(func.sum(Worker.current_jobs)).select_from(Worker))

    return WorkerMetrics(
        total_workers=total,
        idle=idle_r.scalar_one(),
        busy=busy_r.scalar_one(),
        dead=dead_r.scalar_one(),
        total_running_jobs=running_r.scalar_one() or 0,
    )
