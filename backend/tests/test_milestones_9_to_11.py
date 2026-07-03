"""
Milestones 9-11 tests — Scheduler poller, backoff logic, DLQ.

These tests verify the scheduler and worker logic in isolation
(no actual worker process needed — tests the internal logic).
"""
import pytest
from datetime import timedelta
from unittest.mock import AsyncMock, MagicMock

from app.retries.backoff import compute_next_retry_delay
from app.retries.models import BackoffType, RetryPolicy


class TestBackoffCalculation:
    """M9/M11 — Retry backoff strategy calculations."""

    def _make_policy(self, backoff_type, base=60, max_d=3600):
        policy = MagicMock(spec=RetryPolicy)
        policy.backoff_type = backoff_type
        policy.base_delay_seconds = base
        policy.max_delay_seconds = max_d
        return policy

    def test_fixed_backoff_always_same(self):
        policy = self._make_policy(BackoffType.fixed, base=60)
        for attempt in range(1, 6):
            delay = compute_next_retry_delay(attempt, policy)
            assert delay == timedelta(seconds=60), f"Attempt {attempt}: expected 60s, got {delay}"

    def test_linear_backoff_grows_linearly(self):
        policy = self._make_policy(BackoffType.linear, base=30)
        assert compute_next_retry_delay(1, policy) == timedelta(seconds=30)
        assert compute_next_retry_delay(2, policy) == timedelta(seconds=60)
        assert compute_next_retry_delay(3, policy) == timedelta(seconds=90)

    def test_exponential_backoff_doubles(self):
        policy = self._make_policy(BackoffType.exponential, base=10, max_d=10000)
        assert compute_next_retry_delay(1, policy) == timedelta(seconds=10)
        assert compute_next_retry_delay(2, policy) == timedelta(seconds=20)
        assert compute_next_retry_delay(3, policy) == timedelta(seconds=40)
        assert compute_next_retry_delay(4, policy) == timedelta(seconds=80)

    def test_exponential_caps_at_max_delay(self):
        policy = self._make_policy(BackoffType.exponential, base=60, max_d=300)
        # 60 * 2^10 >> 300, so should cap at 300
        delay = compute_next_retry_delay(10, policy)
        assert delay == timedelta(seconds=300)

    def test_fixed_respects_max_delay(self):
        policy = self._make_policy(BackoffType.fixed, base=9999, max_d=100)
        delay = compute_next_retry_delay(1, policy)
        assert delay == timedelta(seconds=100)


class TestJobStateMachine:
    """M8/M9 — Job state transition validation."""

    def test_valid_transitions(self):
        from app.jobs.service import _TRANSITIONS
        from app.jobs.models import JobStatus

        # pending can go to running or cancelled
        assert JobStatus.running in _TRANSITIONS[JobStatus.pending]
        assert JobStatus.cancelled in _TRANSITIONS[JobStatus.pending]

        # running can go to completed, failed, cancelled
        assert JobStatus.completed in _TRANSITIONS[JobStatus.running]
        assert JobStatus.failed in _TRANSITIONS[JobStatus.running]
        assert JobStatus.cancelled in _TRANSITIONS[JobStatus.running]

        # completed is terminal
        assert len(_TRANSITIONS[JobStatus.completed]) == 0

        # dead is terminal
        assert len(_TRANSITIONS[JobStatus.dead]) == 0

    def test_failed_can_retry(self):
        from app.jobs.service import _TRANSITIONS
        from app.jobs.models import JobStatus
        # Failed jobs can go back to pending (for retry)
        assert JobStatus.pending in _TRANSITIONS[JobStatus.failed]


@pytest.mark.asyncio
class TestDLQEndpoints:
    """M11 — Dead Letter Queue API."""

    async def test_list_dlq_empty(self, auth_client):
        from tests.test_milestones_4_to_8 import create_org, create_project
        org = await create_org(auth_client)
        proj = await create_project(auth_client, org["id"])
        resp = await auth_client.get(f"/api/v1/projects/{proj['id']}/dlq")
        assert resp.status_code == 200
        assert resp.json()["total"] == 0

    async def test_dlq_entry_not_found(self, auth_client):
        import uuid
        resp = await auth_client.get(f"/api/v1/dlq/{uuid.uuid4()}")
        assert resp.status_code == 404


@pytest.mark.asyncio
class TestMetrics:
    """M15 — Metrics endpoints."""

    async def test_queue_metrics(self, auth_client):
        from tests.test_milestones_4_to_8 import create_org, create_project, create_queue
        org = await create_org(auth_client)
        proj = await create_project(auth_client, org["id"])
        q = await create_queue(auth_client, proj["id"])
        resp = await auth_client.get(f"/api/v1/metrics/queues/{q['id']}")
        assert resp.status_code == 200
        data = resp.json()
        assert "pending" in data
        assert "running" in data
        assert "completed" in data

    async def test_project_metrics(self, auth_client):
        from tests.test_milestones_4_to_8 import create_org, create_project
        org = await create_org(auth_client)
        proj = await create_project(auth_client, org["id"])
        resp = await auth_client.get(f"/api/v1/metrics/projects/{proj['id']}")
        assert resp.status_code == 200
        data = resp.json()
        assert str(data["project_id"]) == str(proj["id"])
        assert "total_jobs" in data
        assert "queues" in data

    async def test_worker_metrics(self, auth_client):
        resp = await auth_client.get("/api/v1/metrics/workers")
        assert resp.status_code == 200
        data = resp.json()
        assert "total_workers" in data
        assert "idle" in data
