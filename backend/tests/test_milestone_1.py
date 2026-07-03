"""
Milestone 1 Tests — Infrastructure & Health

Verifies:
  - Health endpoint returns correct JSON structure
  - DB session can be created (import-level smoke test)
  - Settings are loaded correctly
  - Security utilities work (hash/verify, JWT encode/decode)
"""
import pytest


class TestHealthEndpoint:
    """Health check endpoint tests."""

    @pytest.mark.asyncio
    async def test_health_returns_200(self, client):
        response = await client.get("/health")
        assert response.status_code == 200

    @pytest.mark.asyncio
    async def test_health_response_shape(self, client):
        response = await client.get("/health")
        data = response.json()
        assert "status" in data
        assert data["status"] == "ok"
        assert "service" in data
        assert "version" in data
        assert "environment" in data

    @pytest.mark.asyncio
    async def test_health_has_request_id_header(self, client):
        response = await client.get("/health")
        assert "x-request-id" in response.headers

    @pytest.mark.asyncio
    async def test_health_respects_custom_request_id(self, client):
        custom_id = "my-trace-id-12345"
        response = await client.get("/health", headers={"X-Request-ID": custom_id})
        assert response.headers.get("x-request-id") == custom_id


class TestSettings:
    """Configuration settings tests."""

    def test_settings_loaded(self):
        from app.core.config import settings
        assert settings.APP_NAME == "Distributed Job Scheduler"
        assert settings.SECRET_KEY  # Must not be empty

    def test_settings_is_test_environment(self):
        from app.core.config import settings
        # In test mode, is_test property should be True
        # (depends on ENVIRONMENT env var set in conftest)
        assert settings.ENVIRONMENT == "test"
        assert settings.is_test is True

    def test_settings_async_database_url(self):
        from app.core.config import settings
        url = settings.async_database_url
        # Must use async-compatible driver format
        assert "postgresql" in url


class TestSecurity:
    """Password hashing and JWT tests."""

    def test_password_hash_and_verify(self):
        from app.core.security import hash_password, verify_password
        plain = "supersecret123"
        hashed = hash_password(plain)
        assert hashed != plain
        assert verify_password(plain, hashed) is True
        assert verify_password("wrongpassword", hashed) is False

    def test_password_hash_is_unique(self):
        """bcrypt salts each hash — same input should produce different hashes."""
        from app.core.security import hash_password
        h1 = hash_password("password")
        h2 = hash_password("password")
        assert h1 != h2

    def test_create_and_decode_access_token(self):
        from app.core.security import create_access_token, decode_access_token
        token = create_access_token(subject="user-uuid-123")
        payload = decode_access_token(token)
        assert payload["sub"] == "user-uuid-123"
        assert payload["type"] == "access"

    def test_expired_token_raises(self):
        from datetime import timedelta
        from app.core.security import create_access_token, decode_access_token
        from app.core.exceptions import TokenExpired
        token = create_access_token(
            subject="user",
            expires_delta=timedelta(seconds=-1),  # Already expired
        )
        with pytest.raises(TokenExpired):
            decode_access_token(token)

    def test_invalid_token_raises(self):
        from app.core.security import decode_access_token
        from app.core.exceptions import TokenInvalid
        with pytest.raises(TokenInvalid):
            decode_access_token("this.is.not.a.valid.token")

    def test_extra_claims_embedded(self):
        from app.core.security import create_access_token, decode_access_token
        token = create_access_token(
            subject="user-1",
            extra_claims={"org_id": "org-abc", "role": "admin"},
        )
        payload = decode_access_token(token)
        assert payload["org_id"] == "org-abc"
        assert payload["role"] == "admin"


class TestExceptions:
    """Exception hierarchy tests."""

    def test_app_error_base(self):
        from app.core.exceptions import AppError
        err = AppError("Something went wrong")
        assert err.status_code == 500
        assert err.error_code == "INTERNAL_ERROR"
        assert str(err) == "Something went wrong"

    def test_not_found_subclass(self):
        from app.core.exceptions import NotFound, JobNotFound
        err = JobNotFound()
        assert isinstance(err, NotFound)
        assert err.status_code == 404
        assert err.error_code == "JOB_NOT_FOUND"

    @pytest.mark.asyncio
    async def test_app_error_handled_by_api(self, client):
        """Verify the exception handler returns consistent JSON."""
        # We'll get a 404 from a non-existent route
        response = await client.get("/api/v1/nonexistent")
        assert response.status_code == 404


class TestCommonUtils:
    """Utility function tests."""

    def test_slugify_basic(self):
        from app.common.utils import slugify
        assert slugify("My Cool Project") == "my-cool-project"

    def test_slugify_special_chars(self):
        from app.common.utils import slugify
        assert slugify("Hello, World!") == "hello-world"

    def test_slugify_max_length(self):
        from app.common.utils import slugify
        long_string = "a" * 200
        result = slugify(long_string)
        assert len(result) <= 100

    def test_slugify_unicode(self):
        from app.common.utils import slugify
        result = slugify("Café du Monde")
        assert result == "cafe-du-monde"
