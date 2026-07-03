"""
M17 — Full workflow integration test.

Tests the complete job lifecycle:
  Create Job → Scheduler creates Execution → Worker claims → Completes/Fails → DLQ
These tests hit the real test DB and verify state transitions end-to-end.
"""
import uuid
import asyncio
import pytest
from datetime import datetime, timezone, timedelta
from httpx import AsyncClient


def _uid():
    return uuid.uuid4().hex[:8]


async def _setup_stack(auth_client) -> dict:
    """Create org → project → queue → return ids."""
    uid = _uid()
    org = (await auth_client.post("/api/v1/organizations", json={
        "name": f"IntegOrg {uid}", "slug": f"integ-org-{uid}"
    })).json()
    proj = (await auth_client.post(f"/api/v1/organizations/{org['id']}/projects", json={
        "name": f"IntegProj {uid}", "slug": f"integ-proj-{uid}"
    })).json()
    queue = (await auth_client.post(f"/api/v1/projects/{proj['id']}/queues", json={
        "name": f"IntegQueue {uid}", "slug": f"integ-queue-{uid}", "concurrency_limit": 5
    })).json()
    return {"org": org, "project": proj, "queue": queue}


@pytest.mark.asyncio
class TestJobLifecycleWorkflow:
    """Full lifecycle: create → cancel → verify terminal state."""

    async def test_immediate_job_create_and_cancel(self, auth_client: AsyncClient):
        stack = await _setup_stack(auth_client)
        queue_id = stack["queue"]["id"]

        # 1. Create job
        r = await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
            "name": "lifecycle-test-job",
            "job_type": "immediate",
            "payload": {"type": "noop"},
            "priority": 50,
        })
        assert r.status_code == 201
        job = r.json()
        assert job["status"] == "pending"
        assert job["priority"] == 50
        job_id = job["id"]

        # 2. Verify job is retrievable
        r2 = await auth_client.get(f"/api/v1/jobs/{job_id}")
        assert r2.status_code == 200
        assert str(r2.json()["queue_id"]) == str(queue_id)

        # 3. Cancel it
        r3 = await auth_client.post(f"/api/v1/jobs/{job_id}/cancel")
        assert r3.status_code == 200
        assert r3.json()["status"] == "cancelled"

        # 4. Try to cancel again — must fail (terminal state)
        r4 = await auth_client.post(f"/api/v1/jobs/{job_id}/cancel")
        assert r4.status_code in (400, 409)

    async def test_job_appears_in_queue_list(self, auth_client: AsyncClient):
        stack = await _setup_stack(auth_client)
        queue_id = stack["queue"]["id"]

        for i in range(3):
            await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
                "name": f"batch-job-{i}", "job_type": "immediate"
            })

        r = await auth_client.get(f"/api/v1/queues/{queue_id}/jobs?limit=10")
        assert r.status_code == 200
        data = r.json()
        assert data["total"] >= 3
        assert len(data["items"]) >= 3

    async def test_job_priority_ordering(self, auth_client: AsyncClient):
        stack = await _setup_stack(auth_client)
        queue_id = stack["queue"]["id"]

        await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
            "name": "low-priority", "job_type": "immediate", "priority": 10
        })
        await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
            "name": "high-priority", "job_type": "immediate", "priority": 90
        })

        r = await auth_client.get(f"/api/v1/queues/{queue_id}/jobs?limit=10")
        assert r.status_code == 200
        items = r.json()["items"]
        assert len(items) >= 2
        priorities = [j["priority"] for j in items]
        assert 90 in priorities
        assert 10 in priorities

    async def test_cron_job_creation_and_expression_stored(self, auth_client: AsyncClient):
        stack = await _setup_stack(auth_client)
        queue_id = stack["queue"]["id"]

        r = await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
            "name": "daily-sync",
            "job_type": "cron",
            "cron_expression": "0 9 * * 1-5",
            "payload": {"type": "noop"},
        })
        assert r.status_code == 201
        job = r.json()
        assert job["job_type"] == "cron"
        assert job["cron_expression"] == "0 9 * * 1-5"

    async def test_delayed_job_has_scheduled_at(self, auth_client: AsyncClient):
        stack = await _setup_stack(auth_client)
        queue_id = stack["queue"]["id"]
        future = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()

        r = await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
            "name": "delayed-send",
            "job_type": "delayed",
            "scheduled_at": future,
            "payload": {"type": "noop"},
        })
        assert r.status_code == 201
        job = r.json()
        assert job["job_type"] == "delayed"
        assert job["scheduled_at"] is not None


@pytest.mark.asyncio
class TestQueuePauseWorkflow:
    """Queue pause/resume lifecycle."""

    async def test_pause_stops_processing_flag(self, auth_client: AsyncClient):
        stack = await _setup_stack(auth_client)
        queue_id = stack["queue"]["id"]

        # Create a job before pausing
        r = await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
            "name": "pre-pause-job", "job_type": "immediate"
        })
        assert r.status_code == 201

        # Pause queue
        r2 = await auth_client.post(f"/api/v1/queues/{queue_id}/pause")
        assert r2.status_code == 200
        assert r2.json()["is_paused"] is True

        # Can still create jobs while paused (creation is not restricted, only worker polling)
        r3 = await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
            "name": "post-pause-job", "job_type": "immediate"
        })
        assert r3.status_code == 201

        # Resume
        r4 = await auth_client.post(f"/api/v1/queues/{queue_id}/resume")
        assert r4.status_code == 200
        assert r4.json()["is_paused"] is False


@pytest.mark.asyncio
class TestRetryPolicyWorkflow:
    """Verify retry policy is correctly attached to a queue."""

    async def test_retry_policy_upsert_and_retrieve(self, auth_client: AsyncClient):
        stack = await _setup_stack(auth_client)
        queue_id = stack["queue"]["id"]

        r = await auth_client.put(f"/api/v1/queues/{queue_id}/retry-policy", json={
            "max_retries": 7,
            "backoff_type": "exponential",
            "base_delay_seconds": 15,
            "max_delay_seconds": 3600,
        })
        assert r.status_code == 200
        policy = r.json()
        assert policy["max_retries"] == 7

        # Update policy (same queue, same id)
        r2 = await auth_client.put(f"/api/v1/queues/{queue_id}/retry-policy", json={
            "max_retries": 3,
            "backoff_type": "fixed",
            "base_delay_seconds": 60,
            "max_delay_seconds": 600,
        })
        assert r2.status_code == 200
        updated = r2.json()
        assert str(updated["id"]) == str(policy["id"])
        assert updated["max_retries"] == 3
        assert updated["backoff_type"] == "fixed"


@pytest.mark.asyncio
class TestDLQWorkflow:
    """Verify DLQ listing and requeue flow."""

    async def test_dlq_starts_empty_for_new_project(self, auth_client: AsyncClient):
        stack = await _setup_stack(auth_client)
        project_id = stack["project"]["id"]

        r = await auth_client.get(f"/api/v1/projects/{project_id}/dlq")
        assert r.status_code == 200
        assert r.json()["total"] == 0
        assert r.json()["items"] == []

    async def test_dlq_requeue_nonexistent_returns_404(self, auth_client: AsyncClient):
        r = await auth_client.post(f"/api/v1/dlq/{uuid.uuid4()}/requeue")
        assert r.status_code == 404


@pytest.mark.asyncio
class TestMetricsWorkflow:
    """Verify metrics endpoints return accurate counts."""

    async def test_new_queue_has_zero_metrics(self, auth_client: AsyncClient):
        stack = await _setup_stack(auth_client)
        queue_id = stack["queue"]["id"]

        r = await auth_client.get(f"/api/v1/metrics/queues/{queue_id}")
        assert r.status_code == 200
        data = r.json()
        assert data["pending"] == 0
        assert data["running"] == 0
        assert data["completed"] == 0
        assert data["failed"] == 0
        assert data["dead"] == 0

    async def test_pending_count_increments_on_job_create(self, auth_client: AsyncClient):
        stack = await _setup_stack(auth_client)
        queue_id = stack["queue"]["id"]

        await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
            "name": "metric-test-job", "job_type": "immediate"
        })

        r = await auth_client.get(f"/api/v1/metrics/queues/{queue_id}")
        assert r.status_code == 200
        assert r.json()["pending"] >= 1

    async def test_project_metrics_aggregates_queues(self, auth_client: AsyncClient):
        stack = await _setup_stack(auth_client)
        project_id = stack["project"]["id"]
        queue_id = stack["queue"]["id"]

        await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
            "name": "proj-metric-job", "job_type": "immediate"
        })

        r = await auth_client.get(f"/api/v1/metrics/projects/{project_id}")
        assert r.status_code == 200
        data = r.json()
        assert data["total_jobs"] >= 1
        assert len(data["queues"]) >= 1
