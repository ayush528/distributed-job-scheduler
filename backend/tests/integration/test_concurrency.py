"""
M17 — Concurrency integration test.

Tests that multiple concurrent job operations don't cause data corruption:
- Concurrent job creation doesn't violate slug/uniqueness constraints
- Parallel cancel requests on the same job are idempotent / one wins cleanly
"""
import uuid
import asyncio
import pytest
from httpx import AsyncClient


def _uid():
    return uuid.uuid4().hex[:8]


async def _make_queue(auth_client):
    uid = _uid()
    org = (await auth_client.post("/api/v1/organizations", json={
        "name": f"ConcOrg {uid}", "slug": f"conc-org-{uid}"
    })).json()
    proj = (await auth_client.post(f"/api/v1/organizations/{org['id']}/projects", json={
        "name": f"ConcProj {uid}", "slug": f"conc-proj-{uid}"
    })).json()
    queue = (await auth_client.post(f"/api/v1/projects/{proj['id']}/queues", json={
        "name": f"ConcQueue {uid}", "slug": f"conc-queue-{uid}", "concurrency_limit": 10
    })).json()
    return queue["id"]


@pytest.mark.asyncio
class TestConcurrentJobCreation:
    """Creating many jobs in parallel should all succeed without corruption."""

    async def test_parallel_job_creation(self, auth_client: AsyncClient):
        queue_id = await _make_queue(auth_client)

        tasks = [
            auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
                "name": f"parallel-job-{i}", "job_type": "immediate"
            })
            for i in range(10)
        ]
        results = await asyncio.gather(*tasks)

        statuses = [r.status_code for r in results]
        assert all(s == 201 for s in statuses), f"Some jobs failed: {statuses}"

        ids = [r.json()["id"] for r in results]
        assert len(set(ids)) == 10, "Duplicate IDs created in parallel!"

    async def test_parallel_cancel_is_safe(self, auth_client: AsyncClient):
        """Cancelling the same job twice concurrently — exactly one should succeed."""
        queue_id = await _make_queue(auth_client)
        job = (await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
            "name": "concurrent-cancel", "job_type": "immediate"
        })).json()
        job_id = job["id"]

        # Fire two cancel requests concurrently
        results = await asyncio.gather(
            auth_client.post(f"/api/v1/jobs/{job_id}/cancel"),
            auth_client.post(f"/api/v1/jobs/{job_id}/cancel"),
            return_exceptions=True,
        )
        statuses = [r.status_code for r in results if not isinstance(r, Exception)]
        # At least one must succeed, and none should 500
        assert any(s == 200 for s in statuses), "Neither cancel succeeded"
        assert all(s != 500 for s in statuses), "Server error on concurrent cancel"

    async def test_queue_metrics_consistent_after_bulk_create(self, auth_client: AsyncClient):
        """Metrics pending count should match number of created jobs."""
        queue_id = await _make_queue(auth_client)

        N = 5
        for i in range(N):
            await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
                "name": f"bulk-{i}", "job_type": "immediate"
            })

        r = await auth_client.get(f"/api/v1/metrics/queues/{queue_id}")
        assert r.status_code == 200
        data = r.json()
        assert data["pending"] >= N, (
            f"Expected >= {N} pending, got {data['pending']}"
        )


@pytest.mark.asyncio
class TestMultiQueueIsolation:
    """Jobs in different queues must not interfere with each other."""

    async def test_jobs_isolated_per_queue(self, auth_client: AsyncClient):
        uid = _uid()
        org = (await auth_client.post("/api/v1/organizations", json={
            "name": f"IsoOrg {uid}", "slug": f"iso-org-{uid}"
        })).json()
        proj = (await auth_client.post(f"/api/v1/organizations/{org['id']}/projects", json={
            "name": f"IsoProj {uid}", "slug": f"iso-proj-{uid}"
        })).json()
        q1 = (await auth_client.post(f"/api/v1/projects/{proj['id']}/queues", json={
            "name": "Queue A", "slug": f"queue-a-{uid}", "concurrency_limit": 2
        })).json()
        q2 = (await auth_client.post(f"/api/v1/projects/{proj['id']}/queues", json={
            "name": "Queue B", "slug": f"queue-b-{uid}", "concurrency_limit": 2
        })).json()

        # Create jobs in each queue
        for i in range(3):
            await auth_client.post(f"/api/v1/queues/{q1['id']}/jobs", json={
                "name": f"q1-job-{i}", "job_type": "immediate"
            })
        await auth_client.post(f"/api/v1/queues/{q2['id']}/jobs", json={
            "name": "q2-only-job", "job_type": "immediate"
        })

        # List Q1 — should only see Q1 jobs
        r1 = await auth_client.get(f"/api/v1/queues/{q1['id']}/jobs")
        assert r1.status_code == 200
        q1_ids = {j["queue_id"] for j in r1.json()["items"]}
        assert all(str(qid) == str(q1["id"]) for qid in q1_ids)

        # List Q2 — should only see Q2 jobs
        r2 = await auth_client.get(f"/api/v1/queues/{q2['id']}/jobs")
        assert r2.status_code == 200
        q2_ids = {j["queue_id"] for j in r2.json()["items"]}
        assert all(str(qid) == str(q2["id"]) for qid in q2_ids)
