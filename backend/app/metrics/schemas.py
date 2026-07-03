"""
Metrics schemas.
"""
from pydantic import BaseModel


class QueueMetrics(BaseModel):
    queue_id: str
    queue_slug: str
    pending: int
    running: int
    completed: int
    failed: int
    dead: int
    total: int


class ProjectMetrics(BaseModel):
    project_id: str
    queues: list[QueueMetrics]
    total_jobs: int
    pending: int
    running: int
    completed: int
    failed: int
    dead: int


class WorkerMetrics(BaseModel):
    total_workers: int
    idle: int
    busy: int
    dead: int
    total_running_jobs: int
