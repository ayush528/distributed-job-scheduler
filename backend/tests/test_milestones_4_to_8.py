"""
Milestones 4-8 tests — Organizations, Projects, Queues, Retry Policies, Jobs.
All resource slugs use UUID-suffixes to prevent cross-test collisions.
"""
import uuid as _uuid
import pytest
from httpx import AsyncClient


# ── Helper fixtures ───────────────────────────────────────────────────────────

def _uid():
    """Short unique suffix for slug uniqueness across test runs."""
    return _uuid.uuid4().hex[:8]


async def create_org(auth_client, name=None, slug=None):
    uid = _uid()
    name = name or f"org-{uid}"
    slug = slug or f"org-{uid}"
    resp = await auth_client.post("/api/v1/organizations", json={"name": name, "slug": slug})
    assert resp.status_code == 201, resp.text
    return resp.json()


async def create_project(auth_client, org_id, name=None, slug=None):
    uid = _uid()
    name = name or f"proj-{uid}"
    slug = slug or f"proj-{uid}"
    resp = await auth_client.post(f"/api/v1/organizations/{org_id}/projects", json={
        "name": name, "slug": slug
    })
    assert resp.status_code == 201, resp.text
    return resp.json()


async def create_queue(auth_client, project_id, name=None, slug=None):
    uid = _uid()
    name = name or f"queue-{uid}"
    slug = slug or f"queue-{uid}"
    resp = await auth_client.post(f"/api/v1/projects/{project_id}/queues", json={
        "name": name, "slug": slug, "concurrency_limit": 5
    })
    assert resp.status_code == 201, resp.text
    return resp.json()


# ── Milestone 4: Organizations ────────────────────────────────────────────────

@pytest.mark.asyncio
class TestOrganizations:
    async def test_create_org(self, auth_client: AsyncClient):
        uid = _uid()
        resp = await auth_client.post("/api/v1/organizations", json={
            "name": f"Acme Corp {uid}", "slug": f"acme-corp-{uid}"
        })
        assert resp.status_code == 201
        data = resp.json()
        assert "Acme Corp" in data["name"]
        assert data["is_active"] is True

    async def test_create_duplicate_slug(self, auth_client: AsyncClient):
        uid = _uid()
        slug = f"dup-slug-{uid}"
        await auth_client.post("/api/v1/organizations", json={"name": f"Org One {uid}", "slug": slug})
        resp = await auth_client.post("/api/v1/organizations", json={"name": f"Org Two {uid}", "slug": slug})
        assert resp.status_code == 409

    async def test_get_org(self, auth_client: AsyncClient):
        org = await create_org(auth_client)
        resp = await auth_client.get(f"/api/v1/organizations/{org['id']}")
        assert resp.status_code == 200
        assert str(resp.json()["id"]) == str(org["id"])

    async def test_get_org_not_found(self, auth_client: AsyncClient):
        resp = await auth_client.get(f"/api/v1/organizations/{_uuid.uuid4()}")
        assert resp.status_code == 404

    async def test_update_org(self, auth_client: AsyncClient):
        uid = _uid()
        org = await create_org(auth_client)
        new_name = f"Updated Name {uid}"
        resp = await auth_client.patch(f"/api/v1/organizations/{org['id']}", json={"name": new_name})
        assert resp.status_code == 200
        assert resp.json()["name"] == new_name

    async def test_delete_org(self, auth_client: AsyncClient):
        org = await create_org(auth_client)
        resp = await auth_client.delete(f"/api/v1/organizations/{org['id']}")
        assert resp.status_code == 204
        resp2 = await auth_client.get(f"/api/v1/organizations/{org['id']}")
        assert resp2.status_code == 404

    async def test_requires_auth(self, client: AsyncClient):
        resp = await client.post("/api/v1/organizations", json={"name": "X", "slug": "x"})
        assert resp.status_code in (401, 403)


# ── Milestone 5: Projects ─────────────────────────────────────────────────────

@pytest.mark.asyncio
class TestProjects:
    async def test_create_project(self, auth_client: AsyncClient):
        org = await create_org(auth_client)
        proj = await create_project(auth_client, org["id"])
        assert proj["organization_id"] == str(org["id"]) or proj["organization_id"] == org["id"]

    async def test_list_projects(self, auth_client: AsyncClient):
        org = await create_org(auth_client)
        await create_project(auth_client, org["id"])
        await create_project(auth_client, org["id"])
        resp = await auth_client.get(f"/api/v1/organizations/{org['id']}/projects")
        assert resp.status_code == 200
        data = resp.json()
        assert data["total"] >= 2

    async def test_project_slug_unique_per_org(self, auth_client: AsyncClient):
        org = await create_org(auth_client)
        uid = _uid()
        slug = f"same-slug-{uid}"
        await create_project(auth_client, org["id"], slug=slug)
        resp = await auth_client.post(f"/api/v1/organizations/{org['id']}/projects", json={
            "name": "P2", "slug": slug
        })
        assert resp.status_code == 409

    async def test_get_project(self, auth_client: AsyncClient):
        org = await create_org(auth_client)
        proj = await create_project(auth_client, org["id"])
        resp = await auth_client.get(f"/api/v1/projects/{proj['id']}")
        assert resp.status_code == 200

    async def test_delete_project(self, auth_client: AsyncClient):
        org = await create_org(auth_client)
        proj = await create_project(auth_client, org["id"])
        resp = await auth_client.delete(f"/api/v1/projects/{proj['id']}")
        assert resp.status_code == 204


# ── Milestone 6: Queues ───────────────────────────────────────────────────────

@pytest.mark.asyncio
class TestQueues:
    async def test_create_queue(self, auth_client: AsyncClient):
        org = await create_org(auth_client)
        proj = await create_project(auth_client, org["id"])
        uid = _uid()
        resp = await auth_client.post(f"/api/v1/projects/{proj['id']}/queues", json={
            "name": f"Main Queue {uid}", "slug": f"main-queue-{uid}", "concurrency_limit": 10
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["concurrency_limit"] == 10
        assert data["is_paused"] is False

    async def test_pause_and_resume_queue(self, auth_client: AsyncClient):
        org = await create_org(auth_client)
        proj = await create_project(auth_client, org["id"])
        q = await create_queue(auth_client, proj["id"])

        resp = await auth_client.post(f"/api/v1/queues/{q['id']}/pause")
        assert resp.status_code == 200
        assert resp.json()["is_paused"] is True

        resp = await auth_client.post(f"/api/v1/queues/{q['id']}/resume")
        assert resp.status_code == 200
        assert resp.json()["is_paused"] is False

    async def test_list_queues(self, auth_client: AsyncClient):
        org = await create_org(auth_client)
        proj = await create_project(auth_client, org["id"])
        await create_queue(auth_client, proj["id"])
        await create_queue(auth_client, proj["id"])
        resp = await auth_client.get(f"/api/v1/projects/{proj['id']}/queues")
        assert resp.status_code == 200
        assert resp.json()["total"] >= 2


# ── Milestone 7: Retry Policies ───────────────────────────────────────────────

@pytest.mark.asyncio
class TestRetryPolicies:
    async def _setup(self, auth_client):
        org = await create_org(auth_client)
        proj = await create_project(auth_client, org["id"])
        q = await create_queue(auth_client, proj["id"])
        return q["id"]

    async def test_create_retry_policy(self, auth_client: AsyncClient):
        queue_id = await self._setup(auth_client)
        resp = await auth_client.put(f"/api/v1/queues/{queue_id}/retry-policy", json={
            "max_retries": 5,
            "backoff_type": "exponential",
            "base_delay_seconds": 30,
            "max_delay_seconds": 1800,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["max_retries"] == 5
        assert data["backoff_type"] == "exponential"

    async def test_get_retry_policy(self, auth_client: AsyncClient):
        queue_id = await self._setup(auth_client)
        await auth_client.put(f"/api/v1/queues/{queue_id}/retry-policy", json={
            "max_retries": 3, "backoff_type": "fixed",
            "base_delay_seconds": 60, "max_delay_seconds": 3600
        })
        resp = await auth_client.get(f"/api/v1/queues/{queue_id}/retry-policy")
        assert resp.status_code == 200
        assert resp.json()["backoff_type"] == "fixed"

    async def test_upsert_is_idempotent(self, auth_client: AsyncClient):
        queue_id = await self._setup(auth_client)
        payload = {"max_retries": 3, "backoff_type": "linear",
                   "base_delay_seconds": 60, "max_delay_seconds": 600}
        resp1 = await auth_client.put(f"/api/v1/queues/{queue_id}/retry-policy", json=payload)
        resp2 = await auth_client.put(f"/api/v1/queues/{queue_id}/retry-policy", json=payload)
        assert resp1.status_code == 200
        assert resp2.status_code == 200
        assert str(resp1.json()["id"]) == str(resp2.json()["id"])

    async def test_delete_retry_policy(self, auth_client: AsyncClient):
        queue_id = await self._setup(auth_client)
        await auth_client.put(f"/api/v1/queues/{queue_id}/retry-policy", json={
            "max_retries": 1, "backoff_type": "fixed",
            "base_delay_seconds": 10, "max_delay_seconds": 60
        })
        resp = await auth_client.delete(f"/api/v1/queues/{queue_id}/retry-policy")
        assert resp.status_code == 204
        resp2 = await auth_client.get(f"/api/v1/queues/{queue_id}/retry-policy")
        assert resp2.status_code == 404


# ── Milestone 8: Jobs ─────────────────────────────────────────────────────────

@pytest.mark.asyncio
class TestJobs:
    async def _setup_queue(self, auth_client):
        org = await create_org(auth_client)
        proj = await create_project(auth_client, org["id"])
        q = await create_queue(auth_client, proj["id"])
        return q["id"]

    async def test_create_immediate_job(self, auth_client: AsyncClient):
        queue_id = await self._setup_queue(auth_client)
        resp = await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
            "name": "my-job",
            "job_type": "immediate",
            "payload": {"type": "noop"},
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "my-job"
        assert data["status"] == "pending"

    async def test_create_cron_job_requires_expression(self, auth_client: AsyncClient):
        queue_id = await self._setup_queue(auth_client)
        resp = await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
            "name": "bad-cron", "job_type": "cron"
            # missing cron_expression
        })
        assert resp.status_code in (400, 422)

    async def test_create_delayed_job_requires_scheduled_at(self, auth_client: AsyncClient):
        queue_id = await self._setup_queue(auth_client)
        resp = await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
            "name": "bad-delayed", "job_type": "delayed"
            # missing scheduled_at
        })
        assert resp.status_code in (400, 422)

    async def test_list_jobs(self, auth_client: AsyncClient):
        queue_id = await self._setup_queue(auth_client)
        await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={"name": "j1", "job_type": "immediate"})
        await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={"name": "j2", "job_type": "immediate"})
        resp = await auth_client.get(f"/api/v1/queues/{queue_id}/jobs")
        assert resp.status_code == 200
        assert resp.json()["total"] >= 2

    async def test_cancel_job(self, auth_client: AsyncClient):
        queue_id = await self._setup_queue(auth_client)
        job_resp = await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
            "name": "cancel-me", "job_type": "immediate"
        })
        job_id = job_resp.json()["id"]
        resp = await auth_client.post(f"/api/v1/jobs/{job_id}/cancel")
        assert resp.status_code == 200
        assert resp.json()["status"] == "cancelled"

    async def test_get_job(self, auth_client: AsyncClient):
        queue_id = await self._setup_queue(auth_client)
        job_resp = await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
            "name": "get-me", "job_type": "immediate"
        })
        job_id = job_resp.json()["id"]
        resp = await auth_client.get(f"/api/v1/jobs/{job_id}")
        assert resp.status_code == 200

    async def test_filter_jobs_by_status(self, auth_client: AsyncClient):
        queue_id = await self._setup_queue(auth_client)
        job_resp = await auth_client.post(f"/api/v1/queues/{queue_id}/jobs", json={
            "name": "to-cancel", "job_type": "immediate"
        })
        job_id = job_resp.json()["id"]
        await auth_client.post(f"/api/v1/jobs/{job_id}/cancel")
        resp = await auth_client.get(f"/api/v1/queues/{queue_id}/jobs?status=cancelled")
        assert resp.status_code == 200
        items = resp.json()["items"]
        assert all(j["status"] == "cancelled" for j in items)
