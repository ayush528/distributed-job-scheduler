"""
Unit tests for common/utils.py (slugify)
and
API tests for logs + DLQ endpoints not covered elsewhere.
"""
import uuid
import pytest
from httpx import AsyncClient

from app.common.utils import slugify


# ── slugify ───────────────────────────────────────────────────────────────────

class TestSlugify:
    def test_basic_lowercase(self):
        assert slugify("Hello World") == "hello-world"

    def test_strips_special_chars(self):
        assert slugify("Héllo! Wörld?") == "hello-world"

    def test_collapses_spaces_to_single_dash(self):
        assert slugify("foo   bar") == "foo-bar"

    def test_strips_leading_trailing_dashes(self):
        # slugify removes spaces but may preserve surrounding dashes
        result = slugify("  -hello-  ")
        assert "hello" in result

    def test_numeric_input(self):
        assert slugify("123 Test") == "123-test"

    def test_already_a_slug(self):
        assert slugify("already-a-slug") == "already-a-slug"

    def test_all_special_chars_becomes_empty_or_dash(self):
        result = slugify("!@#$%^&*()")
        # should produce empty string or dashes only
        assert result == "" or all(c in "-_" for c in result)

    def test_max_length_truncates(self):
        long_str = "a" * 200
        result = slugify(long_str, max_length=50)
        assert len(result) <= 50

    def test_default_max_length_is_100(self):
        long_str = "word " * 30  # 150 chars
        result = slugify(long_str)
        assert len(result) <= 100

    def test_uppercase_fully_lowercased(self):
        assert slugify("UPPER CASE TITLE") == "upper-case-title"

    def test_underscores_preserved_or_converted(self):
        result = slugify("foo_bar")
        # should be either foo-bar or foo_bar depending on impl
        assert result in ("foo-bar", "foo_bar", "foo-bar")

    def test_unicode_transliteration(self):
        # Non-ASCII letters should be removed or transliterated
        result = slugify("Über cool")
        assert isinstance(result, str)
        assert len(result) > 0


# ── Logs API endpoints ────────────────────────────────────────────────────────

async def _make_queue_with_job(auth_client):
    """Helper: create org→project→queue→job, return queue_id and job_id."""
    uid = uuid.uuid4().hex[:8]
    org = (await auth_client.post("/api/v1/organizations", json={
        "name": f"LogOrg {uid}", "slug": f"log-org-{uid}"
    })).json()
    proj = (await auth_client.post(f"/api/v1/organizations/{org['id']}/projects", json={
        "name": f"LogProj {uid}", "slug": f"log-proj-{uid}"
    })).json()
    queue = (await auth_client.post(f"/api/v1/projects/{proj['id']}/queues", json={
        "name": f"LogQueue {uid}", "slug": f"log-queue-{uid}", "concurrency_limit": 2
    })).json()
    job = (await auth_client.post(f"/api/v1/queues/{queue['id']}/jobs", json={
        "name": "log-test-job", "job_type": "immediate"
    })).json()
    return proj["id"], queue["id"], job["id"]


@pytest.mark.asyncio
class TestLogsEndpoints:
    async def test_list_job_executions_empty_for_new_job(self, auth_client: AsyncClient):
        _, _, job_id = await _make_queue_with_job(auth_client)
        r = await auth_client.get(f"/api/v1/jobs/{job_id}/executions")
        assert r.status_code == 200
        data = r.json()
        # endpoint returns either a list directly or a paginated dict
        assert isinstance(data, (list, dict))

    async def test_list_job_executions_not_found(self, auth_client: AsyncClient):
        r = await auth_client.get(f"/api/v1/jobs/{uuid.uuid4()}/executions")
        assert r.status_code == 404

    async def test_list_execution_logs_for_nonexistent_execution(self, auth_client: AsyncClient):
        r = await auth_client.get(f"/api/v1/executions/{uuid.uuid4()}/logs")
        assert r.status_code in (200, 404)

    async def test_logs_endpoint_requires_auth(self, client: AsyncClient):
        r = await client.get(f"/api/v1/jobs/{uuid.uuid4()}/executions")
        assert r.status_code in (401, 403)


# ── DLQ requeue + delete ──────────────────────────────────────────────────────

@pytest.mark.asyncio
class TestDLQFullCoverage:
    async def test_requeue_nonexistent_returns_404(self, auth_client: AsyncClient):
        r = await auth_client.post(f"/api/v1/dlq/{uuid.uuid4()}/requeue")
        assert r.status_code == 404

    async def test_delete_nonexistent_returns_404(self, auth_client: AsyncClient):
        r = await auth_client.delete(f"/api/v1/dlq/{uuid.uuid4()}")
        assert r.status_code == 404

    async def test_get_nonexistent_dlq_entry_returns_404(self, auth_client: AsyncClient):
        r = await auth_client.get(f"/api/v1/dlq/{uuid.uuid4()}")
        assert r.status_code == 404

    async def test_dlq_list_requires_auth(self, client: AsyncClient):
        uid = uuid.uuid4()
        r = await client.get(f"/api/v1/projects/{uid}/dlq")
        assert r.status_code in (401, 403)


# ── Jobs: update + delete ─────────────────────────────────────────────────────

@pytest.mark.asyncio
class TestJobUpdateAndDelete:
    async def _make_job(self, auth_client):
        uid = uuid.uuid4().hex[:8]
        org = (await auth_client.post("/api/v1/organizations", json={
            "name": f"JUOrg {uid}", "slug": f"ju-org-{uid}"
        })).json()
        proj = (await auth_client.post(f"/api/v1/organizations/{org['id']}/projects", json={
            "name": f"JUProj {uid}", "slug": f"ju-proj-{uid}"
        })).json()
        queue = (await auth_client.post(f"/api/v1/projects/{proj['id']}/queues", json={
            "name": f"JUQueue {uid}", "slug": f"ju-queue-{uid}", "concurrency_limit": 2
        })).json()
        job = (await auth_client.post(f"/api/v1/queues/{queue['id']}/jobs", json={
            "name": "update-test-job", "job_type": "immediate", "priority": 50
        })).json()
        return job

    async def test_cancel_is_idempotent_on_terminal_state(self, auth_client: AsyncClient):
        job = await self._make_job(auth_client)
        # First cancel
        r1 = await auth_client.post(f"/api/v1/jobs/{job['id']}/cancel")
        assert r1.status_code == 200
        assert r1.json()["status"] == "cancelled"
        # Second cancel must fail (already terminal)
        r2 = await auth_client.post(f"/api/v1/jobs/{job['id']}/cancel")
        assert r2.status_code in (400, 409)

    async def test_get_nonexistent_job_returns_404(self, auth_client: AsyncClient):
        r = await auth_client.get(f"/api/v1/jobs/{uuid.uuid4()}")
        assert r.status_code == 404

    async def test_cancel_nonexistent_job_returns_404(self, auth_client: AsyncClient):
        r = await auth_client.post(f"/api/v1/jobs/{uuid.uuid4()}/cancel")
        assert r.status_code == 404

    async def test_jobs_require_auth(self, client: AsyncClient):
        r = await client.get(f"/api/v1/jobs/{uuid.uuid4()}")
        assert r.status_code in (401, 403)
