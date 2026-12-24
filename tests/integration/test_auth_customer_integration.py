"""Cross-service integration tests between Auth Service and Customer Service."""

from __future__ import annotations

import importlib
import sys
from pathlib import Path

import httpx
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

REPO_ROOT = Path(__file__).resolve().parents[2]
AUTH_DIR = REPO_ROOT / "services" / "auth-service"
CUST_DIR = REPO_ROOT / "services" / "customer-service"


def _load_service_module(service_dir: Path, prefix: str):
    """Load an isolated copy of a service's app package without sys.modules collisions."""
    for mod_name in list(sys.modules.keys()):
        if mod_name == "app" or mod_name.startswith("app."):
            del sys.modules[mod_name]
    sys.path.insert(0, str(REPO_ROOT))
    sys.path.insert(0, str(service_dir))
    main_mod = importlib.import_module("app.main")
    db_mod = importlib.import_module("app.db.session")
    deps_mod = importlib.import_module("app.api.deps")
    client_mod = importlib.import_module("app.clients.customer_client") if (service_dir / "app" / "clients").exists() else None
    sys.path.remove(str(service_dir))
    return main_mod, db_mod, deps_mod, client_mod


@pytest_asyncio.fixture
async def services(tmp_path: Path):
    # Load Customer Service first
    cust_main, cust_db, _, _ = _load_service_module(CUST_DIR, "cust")
    cust_engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'cust.db'}")
    async with cust_engine.begin() as conn:
        await conn.run_sync(cust_db.Base.metadata.create_all)
    cust_maker = async_sessionmaker(bind=cust_engine, class_=AsyncSession, expire_on_commit=False)

    cust_app = cust_main.create_app()

    async def _cust_db_override():
        async with cust_maker() as s:
            yield s

    cust_app.dependency_overrides[cust_db.get_db] = _cust_db_override

    # Load Auth Service
    auth_main, auth_db, auth_deps, auth_client_mod = _load_service_module(AUTH_DIR, "auth")
    auth_engine = create_async_engine(f"sqlite+aiosqlite:///{tmp_path / 'auth.db'}")
    async with auth_engine.begin() as conn:
        await conn.run_sync(auth_db.Base.metadata.create_all)
    auth_maker = async_sessionmaker(bind=auth_engine, class_=AsyncSession, expire_on_commit=False)

    auth_app = auth_main.create_app()

    async def _auth_db_override():
        async with auth_maker() as s:
            yield s

    auth_app.dependency_overrides[auth_db.get_db] = _auth_db_override

    # Bridge Auth -> Customer via ASGITransport
    cust_transport = httpx.ASGITransport(app=cust_app)

    class AsgiCustomerClient(auth_client_mod.CustomerClient):
        def __init__(self, fail_mode: str | None = None):
            super().__init__(base_url="http://customer-service", timeout=1.0, max_retries=1)
            self.fail_mode = fail_mode

        async def create_customer_profile(self, **kwargs):
            if self.fail_mode == "unavailable":
                from shared.common.exceptions import ServiceUnavailableError

                raise ServiceUnavailableError("Customer service unavailable")
            if self.fail_mode == "timeout":
                raise httpx.ReadTimeout("Simulated timeout")

            from shared.common.logging import correlation_id_var
            from shared.common.security import create_service_token

            headers = {
                "X-Service-Token": create_service_token(self.service_name, self.service_secret),
                "X-Correlation-ID": correlation_id_var.get() or "",
            }
            payload = {
                "auth_user_id": kwargs["auth_user_id"],
                "email": kwargs["email"],
                "first_name": kwargs["first_name"],
                "last_name": kwargs["last_name"],
                "phone_number": kwargs["phone_number"],
            }
            async with httpx.AsyncClient(transport=cust_transport, base_url="http://customer-service") as c:
                resp = await c.post("/api/v1/customers", json=payload, headers=headers)
                resp.raise_for_status()
                return resp.json()

    yield auth_app, cust_app, auth_deps, AsgiCustomerClient

    await auth_engine.dispose()
    await cust_engine.dispose()


@pytest.mark.asyncio
async def test_end_to_end_registration_and_profile_access(services):
    auth_app, cust_app, auth_deps, AsgiCustomerClient = services
    auth_app.dependency_overrides[auth_deps.get_customer_client] = lambda: AsgiCustomerClient()

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=auth_app), base_url="http://auth") as auth_c:
        reg = await auth_c.post(
            "/api/v1/auth/register",
            json={
                "email": "e2e@example.com",
                "password": "E2ePassword123!",
                "first_name": "E2E",
                "last_name": "User",
                "phone_number": "+919876543210",
            },
            headers={"X-Correlation-ID": "corr-e2e-001"},
        )
        assert reg.status_code == 201
        assert reg.headers.get("X-Correlation-ID") == "corr-e2e-001"
        token = reg.json()["access_token"]

    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=cust_app), base_url="http://cust") as cust_c:
        me = await cust_c.get("/api/v1/customers/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["email"] == "e2e@example.com"


@pytest.mark.asyncio
async def test_partial_registration_recovery_after_customer_service_failure(services):
    auth_app, cust_app, auth_deps, AsgiCustomerClient = services
    payload = {
        "email": "recover@example.com",
        "password": "RecoverPass123!",
        "first_name": "Rec",
        "last_name": "User",
        "phone_number": "+919876543299",
    }

    # 1. Customer Service unavailable -> 503
    auth_app.dependency_overrides[auth_deps.get_customer_client] = lambda: AsgiCustomerClient(fail_mode="unavailable")
    async with httpx.AsyncClient(transport=httpx.ASGITransport(app=auth_app), base_url="http://auth") as auth_c:
        fail_resp = await auth_c.post("/api/v1/auth/register", json=payload)
        assert fail_resp.status_code == 503

        # 2. Customer Service recovers -> retry succeeds seamlessly without duplicate error
        auth_app.dependency_overrides[auth_deps.get_customer_client] = lambda: AsgiCustomerClient()
        ok_resp = await auth_c.post("/api/v1/auth/register", json=payload)
        assert ok_resp.status_code == 201
        assert ok_resp.json()["registration_status"] == "ACTIVE"

        # 3. Subsequent duplicate attempt -> 409 Conflict
        dup_resp = await auth_c.post("/api/v1/auth/register", json=payload)
        assert dup_resp.status_code == 409
