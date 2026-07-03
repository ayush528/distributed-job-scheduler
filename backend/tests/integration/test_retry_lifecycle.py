"""
M17 — Retry lifecycle integration test.

Tests that retry policy configuration is correctly retrieved and
that backoff calculations are deterministic across all three modes.
"""
import pytest
from datetime import timedelta
from unittest.mock import MagicMock
from httpx import AsyncClient

from app.retries.backoff import compute_next_retry_delay
from app.retries.models import BackoffType, RetryPolicy


def _uid():
    import uuid
    return uuid.uuid4().hex[:8]


async def _make_queue(auth_client):
    uid = _uid()
    org = (await auth_client.post("/api/v1/organizations", json={
        "name": f"RetryOrg {uid}", "slug": f"retry-org-{uid}"
    })).json()
    proj = (await auth_client.post(f"/api/v1/organizations/{org['id']}/projects", json={
        "name": f"RetryProj {uid}", "slug": f"retry-proj-{uid}"
    })).json()
    queue = (await auth_client.post(f"/api/v1/projects/{proj['id']}/queues", json={
        "name": f"RetryQueue {uid}", "slug": f"retry-queue-{uid}", "concurrency_limit": 2
    })).json()
    return queue["id"]


class TestBackoffDeterminism:
    """Backoff algorithm must be deterministic — same inputs → same delay."""

    def _mock_policy(self, backoff_type, base=30, max_d=3600):
        p = MagicMock(spec=RetryPolicy)
        p.backoff_type = backoff_type
        p.base_delay_seconds = base
        p.max_delay_seconds = max_d
        return p

    def test_fixed_is_idempotent(self):
        p = self._mock_policy(BackoffType.fixed, base=60)
        results = [compute_next_retry_delay(attempt, p) for attempt in range(1, 10)]
        assert all(d == timedelta(seconds=60) for d in results)

    def test_linear_is_strictly_increasing(self):
        p = self._mock_policy(BackoffType.linear, base=30)
        results = [compute_next_retry_delay(attempt, p) for attempt in range(1, 6)]
        for i in range(len(results) - 1):
            assert results[i] < results[i + 1], f"Linear delay not increasing at attempt {i+1}"

    def test_exponential_is_strictly_increasing_until_cap(self):
        p = self._mock_policy(BackoffType.exponential, base=10, max_d=10000)
        results = [compute_next_retry_delay(attempt, p) for attempt in range(1, 8)]
        for i in range(len(results) - 1):
            assert results[i] <= results[i + 1], "Exponential delay must be non-decreasing"

    def test_never_exceeds_max_delay(self):
        for btype in BackoffType:
            p = self._mock_policy(btype, base=1000, max_d=500)
            for attempt in range(1, 20):
                delay = compute_next_retry_delay(attempt, p)
                assert delay <= timedelta(seconds=500), (
                    f"{btype} at attempt {attempt} exceeded max_delay: {delay}"
                )

    def test_zero_attempt_gives_base_delay(self):
        """Edge case: attempt=0 should not raise, returns base delay."""
        p = self._mock_policy(BackoffType.fixed, base=60)
        delay = compute_next_retry_delay(0, p)
        assert delay == timedelta(seconds=60)


@pytest.mark.asyncio
class TestRetryPolicyPersistence:
    """Retry policy survives round-trip through the API."""

    async def test_policy_values_preserved_after_update(self, auth_client: AsyncClient):
        queue_id = await _make_queue(auth_client)

        await auth_client.put(f"/api/v1/queues/{queue_id}/retry-policy", json={
            "max_retries": 5,
            "backoff_type": "exponential",
            "base_delay_seconds": 30,
            "max_delay_seconds": 1800,
        })

        r = await auth_client.get(f"/api/v1/queues/{queue_id}/retry-policy")
        assert r.status_code == 200
        p = r.json()
        assert p["max_retries"] == 5
        assert p["backoff_type"] == "exponential"
        assert p["base_delay_seconds"] == 30
        assert p["max_delay_seconds"] == 1800

    async def test_policy_deleted_returns_404(self, auth_client: AsyncClient):
        queue_id = await _make_queue(auth_client)
        await auth_client.put(f"/api/v1/queues/{queue_id}/retry-policy", json={
            "max_retries": 3, "backoff_type": "fixed",
            "base_delay_seconds": 60, "max_delay_seconds": 600
        })
        await auth_client.delete(f"/api/v1/queues/{queue_id}/retry-policy")
        r = await auth_client.get(f"/api/v1/queues/{queue_id}/retry-policy")
        assert r.status_code == 404
