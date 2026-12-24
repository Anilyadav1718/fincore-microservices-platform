"""FastAPI authentication and authorization dependencies for Customer Service."""

from __future__ import annotations

from dataclasses import dataclass

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import get_settings
from shared.common.exceptions import ForbiddenError, UnauthorizedError
from shared.common.security import Role, decode_jwt_token, verify_service_token

_bearer = HTTPBearer(auto_error=False)


@dataclass(frozen=True)
class CallerIdentity:
    sub: str
    role: str
    is_service: bool = False


async def get_caller_identity(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    x_service_token: str | None = Header(default=None, alias="X-Service-Token"),
) -> CallerIdentity:
    settings = get_settings()
    if x_service_token:
        service_name = verify_service_token(x_service_token, settings.SERVICE_AUTH_SECRET)
        return CallerIdentity(sub=service_name, role=Role.INTERNAL_SERVICE.value, is_service=True)

    if credentials is None:
        raise UnauthorizedError("Missing authentication credentials")

    payload = decode_jwt_token(
        credentials.credentials,
        secret_key=settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
        expected_type="access",
    )
    return CallerIdentity(sub=payload["sub"], role=payload.get("role", Role.CUSTOMER.value), is_service=False)


async def get_authenticated_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> CallerIdentity:
    if credentials is None:
        raise UnauthorizedError("Missing Bearer token")
    settings = get_settings()
    payload = decode_jwt_token(
        credentials.credentials,
        secret_key=settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
        expected_type="access",
    )
    return CallerIdentity(sub=payload["sub"], role=payload.get("role", Role.CUSTOMER.value), is_service=False)


def require_service_or_self(caller: CallerIdentity, auth_user_id: str) -> None:
    if caller.is_service or caller.role == Role.ADMIN.value:
        return
    if caller.sub != auth_user_id:
        raise ForbiddenError("Cannot create profile for another user")
