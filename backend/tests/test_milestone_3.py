"""
Milestone 3 tests — Authentication (register, login, /me).
"""
import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
class TestRegister:
    async def test_register_success(self, client: AsyncClient):
        import uuid
        unique_email = f"newuser_{uuid.uuid4().hex[:8]}@example.com"
        resp = await client.post("/api/v1/auth/register", json={
            "email": unique_email,
            "password": "securepassword123",
            "full_name": "Test User",
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["email"] == unique_email
        assert data["full_name"] == "Test User"
        assert "id" in data
        assert "hashed_password" not in data

    async def test_register_duplicate_email(self, client: AsyncClient):
        payload = {"email": "dup@example.com", "password": "password123"}
        await client.post("/api/v1/auth/register", json=payload)
        resp = await client.post("/api/v1/auth/register", json=payload)
        assert resp.status_code == 409
        assert resp.json()["error_code"] == "DUPLICATE_EMAIL"

    async def test_register_short_password(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/register", json={
            "email": "short@example.com",
            "password": "123",
        })
        assert resp.status_code == 422

    async def test_register_invalid_email(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/register", json={
            "email": "not-an-email",
            "password": "password123",
        })
        assert resp.status_code == 422


@pytest.mark.asyncio
class TestLogin:
    async def test_login_success(self, client: AsyncClient, test_user_token: str):
        """test_user_token fixture already exercises login; just test token is a string."""
        assert isinstance(test_user_token, str)
        assert len(test_user_token) > 20

    async def test_login_wrong_password(self, client: AsyncClient):
        await client.post("/api/v1/auth/register", json={
            "email": "logintest@example.com", "password": "correctpassword"
        })
        resp = await client.post("/api/v1/auth/login", json={
            "email": "logintest@example.com", "password": "wrongpassword"
        })
        assert resp.status_code == 401
        data = resp.json()
        assert data.get("error_code") == "INVALID_CREDENTIALS" or data.get("error") == "INVALID_CREDENTIALS"

    async def test_login_unknown_email(self, client: AsyncClient):
        resp = await client.post("/api/v1/auth/login", json={
            "email": "nobody@example.com", "password": "password123"
        })
        assert resp.status_code == 401

    async def test_login_returns_bearer_token(self, client: AsyncClient):
        await client.post("/api/v1/auth/register", json={
            "email": "tokentest@example.com", "password": "password123"
        })
        resp = await client.post("/api/v1/auth/login", json={
            "email": "tokentest@example.com", "password": "password123"
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["token_type"] == "bearer"
        assert "access_token" in data


@pytest.mark.asyncio
class TestMe:
    async def test_me_with_valid_token(self, auth_client: AsyncClient):
        resp = await auth_client.get("/api/v1/auth/me")
        assert resp.status_code == 200
        data = resp.json()
        assert "email" in data
        assert "id" in data

    async def test_me_without_token(self, client: AsyncClient):
        resp = await client.get("/api/v1/auth/me")
        # HTTPBearer returns 403 when no token provided
        assert resp.status_code in (401, 403)

    async def test_me_with_invalid_token(self, client: AsyncClient):
        resp = await client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer invalid.token.here"}
        )
        assert resp.status_code == 401
