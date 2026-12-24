"""Automated unit and API tests for Authentication Service."""

from __future__ import annotations

import sys
from datetime import timedelta
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

SERVICE_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[3]
for mod_name in list(sys.modules.keys()):
    if mod_name == "app" or mod_name.startswith("app."):
        del sys.modules[mod_name]
sys.path = [p for p in sys.path if "customer-service" not in p]
for p in (str(REPO_ROOT), str(SERVICE_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.api.deps import get_customer_client  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.db.session import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models.user import User  # noqa: E402
from shared.common.security import create_jwt_token  # noqa: E402


class MockCustomerClient:
    def __init__(self, should_fail: bool = False) -> None:
        self.should_fail = should_fail
        self.calls = 0

    async def create_customer_profile(self, **kwargs):
        self.calls += 1
        if self.should_fail:
            from shared.common.exceptions import ServiceUnavailableError

            raise ServiceUnavailableError("Customer service down")
        return {"id": "cust-11111111-1111-1111-1111-111111111111", "auth_user_id": kwargs["auth_user_id"]}


@pytest_asyncio.fixture
async def db_session(tmp_path: Path):
    db_file = tmp_path / "test_auth.db"
    engine = create_async_engine(f"sqlite+aiosqlite:///{db_file}")
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    session_maker = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    async with session_maker() as session:
        yield session
    await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession):
    app = create_app()
    mock_cust = MockCustomerClient()

    async def _override_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_customer_client] = lambda: mock_cust

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


def _reg_payload(email: str = "alice@example.com", password: str = "StrongPass123!"):
    return {
        "email": email,
        "password": password,
        "first_name": "Alice",
        "last_name": "Smith",
        "phone_number": "+919876543210",
    }


@pytest.mark.asyncio
async def test_register_and_me_success(client: httpx.AsyncClient):
    resp = await client.post("/api/v1/auth/register", json=_reg_payload())
    assert resp.status_code == 201
    data = resp.json()
    assert data["email"] == "alice@example.com"
    assert data["registration_status"] == "ACTIVE"
    assert data["access_token"]
    assert data["refresh_token"]

    me = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"})
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"


@pytest.mark.asyncio
async def test_duplicate_registration(client: httpx.AsyncClient):
    r1 = await client.post("/api/v1/auth/register", json=_reg_payload())
    assert r1.status_code == 201
    r2 = await client.post("/api/v1/auth/register", json=_reg_payload())
    assert r2.status_code == 409


@pytest.mark.asyncio
async def test_invalid_email_and_weak_password(client: httpx.AsyncClient):
    bad_email = await client.post("/api/v1/auth/register", json=_reg_payload(email="not-an-email"))
    assert bad_email.status_code == 422

    weak_pw = await client.post("/api/v1/auth/register", json=_reg_payload(password="weak"))
    assert weak_pw.status_code == 422

    no_upper = await client.post("/api/v1/auth/register", json=_reg_payload(password="lowercase123"))
    assert no_upper.status_code == 400


@pytest.mark.asyncio
async def test_login_success_and_invalid_credentials(client: httpx.AsyncClient):
    await client.post("/api/v1/auth/register", json=_reg_payload())

    ok = await client.post("/api/v1/auth/login", json={"email": "alice@example.com", "password": "StrongPass123!"})
    assert ok.status_code == 200
    assert ok.json()["access_token"]

    wrong_pw = await client.post("/api/v1/auth/login", json={"email": "alice@example.com", "password": "WrongPassword1"})
    assert wrong_pw.status_code == 401
    assert wrong_pw.json()["error"]["message"] == "Invalid email or password"

    no_user = await client.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "WrongPassword1"})
    assert no_user.status_code == 401
    assert no_user.json()["error"]["message"] == "Invalid email or password"


@pytest.mark.asyncio
async def test_expired_and_invalid_jwt(client: httpx.AsyncClient):
    unauth = await client.get("/api/v1/auth/me")
    assert unauth.status_code == 401

    invalid = await client.get("/api/v1/auth/me", headers={"Authorization": "Bearer not.a.jwt"})
    assert invalid.status_code == 401

    settings = get_settings()
    expired_token, _, _ = create_jwt_token(
        subject="00000000-0000-0000-0000-000000000001",
        role="CUSTOMER",
        token_type="access",
        secret_key=settings.JWT_SECRET_KEY,
        expires_delta=timedelta(seconds=-10),
    )
    expired = await client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {expired_token}"})
    assert expired.status_code == 401


@pytest.mark.asyncio
async def test_refresh_rotation_reuse_detection_and_logout(client: httpx.AsyncClient):
    reg = await client.post("/api/v1/auth/register", json=_reg_payload())
    rt1 = reg.json()["refresh_token"]

    ref1 = await client.post("/api/v1/auth/refresh", json={"refresh_token": rt1})
    assert ref1.status_code == 200
    rt2 = ref1.json()["refresh_token"]
    assert rt2 != rt1

    # Reusing rt1 triggers token-family revocation
    reuse = await client.post("/api/v1/auth/refresh", json={"refresh_token": rt1})
    assert reuse.status_code == 401

    # rt2 in the same family is now also revoked
    revoked_rt2 = await client.post("/api/v1/auth/refresh", json={"refresh_token": rt2})
    assert revoked_rt2.status_code == 401

    # Fresh login + explicit logout
    login = await client.post("/api/v1/auth/login", json={"email": "alice@example.com", "password": "StrongPass123!"})
    rt3 = login.json()["refresh_token"]
    out = await client.post("/api/v1/auth/logout", json={"refresh_token": rt3})
    assert out.status_code == 200

    after_logout = await client.post("/api/v1/auth/refresh", json={"refresh_token": rt3})
    assert after_logout.status_code == 401


@pytest.mark.asyncio
async def test_inactive_account_blocked(client: httpx.AsyncClient, db_session: AsyncSession):
    await client.post("/api/v1/auth/register", json=_reg_payload())
    from sqlalchemy import update

    await db_session.execute(update(User).where(User.email == "alice@example.com").values(is_active=False))
    await db_session.commit()

    resp = await client.post("/api/v1/auth/login", json={"email": "alice@example.com", "password": "StrongPass123!"})
    assert resp.status_code == 403
