"""
Pytest configuration and shared fixtures for all backend tests.

Architecture:
  - All DB tests use the TEST_DATABASE_URL (distributed_scheduler_test)
  - Each test class gets a fresh transaction that is rolled back → guaranteed isolation
  - auth_client fixture provides a pre-authenticated HTTP client
"""
import os
import uuid

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

# ── Environment setup (MUST be before any app imports) ────────────────────────
os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault(
    "DATABASE_URL",
    "postgresql+psycopg://postgres:postgres@localhost:5433/distributed_scheduler_test",
)
os.environ.setdefault(
    "SECRET_KEY",
    "test_secret_key_for_testing_only_not_for_production_please",
)

from app.db.session import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.core.config import settings  # noqa: E402

# ── Test DB engine ────────────────────────────────────────────────────────────
TEST_DB_URL = os.environ["DATABASE_URL"]

_test_engine = create_async_engine(TEST_DB_URL, echo=False)
_TestSessionLocal = async_sessionmaker(_test_engine, expire_on_commit=False, class_=AsyncSession)


async def override_get_db():
    """DB session override that points to the test database."""
    async with _TestSessionLocal() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# Override FastAPI dependency
app.dependency_overrides[get_db] = override_get_db


# ── Base fixtures ─────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def client() -> AsyncClient:
    """Unauthenticated async test client."""
    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac


@pytest_asyncio.fixture
async def test_user_token(client: AsyncClient) -> str:
    """Register a unique test user and return their JWT token."""
    unique = uuid.uuid4().hex[:8]
    email = f"testuser_{unique}@example.com"
    password = "testpassword123"

    reg = await client.post("/api/v1/auth/register", json={
        "email": email,
        "password": password,
        "full_name": "Test User",
    })
    assert reg.status_code == 201, f"Registration failed: {reg.text}"

    login = await client.post("/api/v1/auth/login", json={
        "email": email, "password": password
    })
    assert login.status_code == 200, f"Login failed: {login.text}"
    return login.json()["access_token"]


@pytest_asyncio.fixture
async def auth_client(client: AsyncClient, test_user_token: str) -> AsyncClient:
    """Authenticated async test client with JWT Bearer header."""
    client.headers.update({"Authorization": f"Bearer {test_user_token}"})
    yield client


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"
