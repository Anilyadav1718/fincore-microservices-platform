"""Automated unit and API tests for Customer Service."""

from __future__ import annotations

import sys
import uuid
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
sys.path = [p for p in sys.path if "auth-service" not in p]
for p in (str(REPO_ROOT), str(SERVICE_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from app.core.config import get_settings  # noqa: E402
from app.db.session import Base, get_db  # noqa: E402
from app.main import create_app  # noqa: E402
from shared.common.security import create_jwt_token, create_service_token  # noqa: E402


@pytest_asyncio.fixture
async def db_session(tmp_path: Path):
    db_file = tmp_path / "test_customer.db"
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

    async def _override_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


def _user_token(sub: str, role: str = "CUSTOMER") -> str:
    settings = get_settings()
    token, _, _ = create_jwt_token(
        subject=sub,
        role=role,
        token_type="access",
        secret_key=settings.JWT_SECRET_KEY,
        expires_delta=timedelta(minutes=15),
    )
    return token


def _service_headers() -> dict[str, str]:
    settings = get_settings()
    return {"X-Service-Token": create_service_token("auth-service", settings.SERVICE_AUTH_SECRET)}


@pytest.mark.asyncio
async def test_create_retrieve_update_customer_profile(client: httpx.AsyncClient):
    uid = str(uuid.uuid4())
    payload = {
        "auth_user_id": uid,
        "first_name": "Bob",
        "last_name": "Builder",
        "email": "bob@example.com",
        "phone_number": "+919876543210",
    }
    created = await client.post("/api/v1/customers", json=payload, headers=_service_headers())
    assert created.status_code == 201
    cust_id = created.json()["id"]

    # Idempotent retry returns 200 with same profile
    retry = await client.post("/api/v1/customers", json=payload, headers=_service_headers())
    assert retry.status_code == 200
    assert retry.json()["id"] == cust_id

    # Retrieve /me
    tok = _user_token(uid)
    me = await client.get("/api/v1/customers/me", headers={"Authorization": f"Bearer {tok}"})
    assert me.status_code == 200
    assert me.json()["first_name"] == "Bob"

    # Partial update /me
    patched = await client.patch(
        "/api/v1/customers/me",
        json={"first_name": "Robert"},
        headers={"Authorization": f"Bearer {tok}"},
    )
    assert patched.status_code == 200
    assert patched.json()["first_name"] == "Robert"
    assert patched.json()["last_name"] == "Builder"


@pytest.mark.asyncio
async def test_invalid_profile_data_and_unauthorized_access(client: httpx.AsyncClient):
    unauth = await client.get("/api/v1/customers/me")
    assert unauth.status_code == 401

    uid = str(uuid.uuid4())
    bad = await client.post(
        "/api/v1/customers",
        json={
            "auth_user_id": uid,
            "first_name": "Bad",
            "last_name": "Phone",
            "email": "bad@example.com",
            "phone_number": "abc123",
        },
        headers=_service_headers(),
    )
    assert bad.status_code == 422


@pytest.mark.asyncio
async def test_cross_customer_blocked_and_admin_allowed(client: httpx.AsyncClient):
    uid1 = str(uuid.uuid4())
    uid2 = str(uuid.uuid4())
    c1 = await client.post(
        "/api/v1/customers",
        json={
            "auth_user_id": uid1,
            "first_name": "User",
            "last_name": "One",
            "email": "one@example.com",
            "phone_number": "+919876543211",
        },
        headers=_service_headers(),
    )
    cust1_id = c1.json()["id"]

    # Another customer cannot view cust1
    tok2 = _user_token(uid2, role="CUSTOMER")
    forbidden = await client.get(f"/api/v1/customers/{cust1_id}", headers={"Authorization": f"Bearer {tok2}"})
    assert forbidden.status_code == 403

    # Admin can view cust1
    admin_tok = _user_token(str(uuid.uuid4()), role="ADMIN")
    allowed = await client.get(f"/api/v1/customers/{cust1_id}", headers={"Authorization": f"Bearer {admin_tok}"})
    assert allowed.status_code == 200
    assert allowed.json()["email"] == "one@example.com"


@pytest.mark.asyncio
async def test_duplicate_email_constraint(client: httpx.AsyncClient):
    await client.post(
        "/api/v1/customers",
        json={
            "auth_user_id": str(uuid.uuid4()),
            "first_name": "A",
            "last_name": "B",
            "email": "dup@example.com",
            "phone_number": "+919876543212",
        },
        headers=_service_headers(),
    )
    dup = await client.post(
        "/api/v1/customers",
        json={
            "auth_user_id": str(uuid.uuid4()),
            "first_name": "C",
            "last_name": "D",
            "email": "dup@example.com",
            "phone_number": "+919876543213",
        },
        headers=_service_headers(),
    )
    assert dup.status_code == 409
