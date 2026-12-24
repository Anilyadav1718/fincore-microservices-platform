"""FastAPI dependencies for Authentication Service."""

from __future__ import annotations

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.customer_client import CustomerClient
from app.core.config import get_settings
from app.db.session import get_db
from app.models.user import User
from app.repositories.user_repository import UserRepository
from shared.common.exceptions import ForbiddenError, UnauthorizedError
from shared.common.security import decode_jwt_token

_bearer = HTTPBearer(auto_error=False)


def get_customer_client() -> CustomerClient:
    return CustomerClient()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    db: AsyncSession = Depends(get_db),
) -> User:
    if credentials is None:
        raise UnauthorizedError("Missing Bearer token")
    settings = get_settings()
    payload = decode_jwt_token(
        credentials.credentials,
        secret_key=settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
        expected_type="access",
    )
    user = await UserRepository(db).get_by_id(payload["sub"])
    if user is None:
        raise UnauthorizedError("User not found")
    if not user.is_active:
        raise ForbiddenError("Account is inactive", code="ACCOUNT_INACTIVE")
    return user
