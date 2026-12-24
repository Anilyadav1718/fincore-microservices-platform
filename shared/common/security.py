"""Shared JWT and internal service-to-service authentication utilities."""

from __future__ import annotations

import hmac
import hashlib
import time
import uuid
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any

import jwt
from jwt import InvalidTokenError

from shared.common.exceptions import UnauthorizedError


class Role(str, Enum):
    CUSTOMER = "CUSTOMER"
    ADMIN = "ADMIN"
    SUPPORT = "SUPPORT"
    INTERNAL_SERVICE = "INTERNAL_SERVICE"


def create_jwt_token(
    *,
    subject: str,
    role: str,
    token_type: str,
    secret_key: str,
    algorithm: str = "HS256",
    expires_delta: timedelta,
    jti: str | None = None,
) -> tuple[str, str, datetime]:
    """Create a signed JWT token and return (encoded_token, jti, expires_at)."""
    now = datetime.now(timezone.utc)
    expires_at = now + expires_delta
    token_jti = jti or str(uuid.uuid4())
    payload: dict[str, Any] = {
        "sub": subject,
        "role": role,
        "type": token_type,
        "jti": token_jti,
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    encoded = jwt.encode(payload, secret_key, algorithm=algorithm)
    return encoded, token_jti, expires_at


def decode_jwt_token(
    token: str,
    *,
    secret_key: str,
    algorithm: str = "HS256",
    expected_type: str | None = None,
) -> dict[str, Any]:
    """Verify and decode a JWT token, raising UnauthorizedError on any failure."""
    try:
        payload = jwt.decode(token, secret_key, algorithms=[algorithm])
    except InvalidTokenError as exc:
        raise UnauthorizedError("Invalid or expired token") from exc

    if expected_type and payload.get("type") != expected_type:
        raise UnauthorizedError("Invalid token type")
    if not payload.get("sub") or not payload.get("jti"):
        raise UnauthorizedError("Malformed token claims")
    return payload


def create_service_token(service_name: str, secret: str) -> str:
    """Create an HMAC-signed internal service token: `<service>:<timestamp>:<signature>`."""
    ts = str(int(time.time()))
    msg = f"{service_name}:{ts}".encode("utf-8")
    sig = hmac.new(secret.encode("utf-8"), msg, hashlib.sha256).hexdigest()
    return f"{service_name}:{ts}:{sig}"


def verify_service_token(token: str, secret: str, max_age_seconds: int = 300) -> str:
    """Verify an HMAC-signed internal service token and return the calling service name."""
    parts = token.split(":")
    if len(parts) != 3:
        raise UnauthorizedError("Invalid service token format")
    service_name, ts_str, provided_sig = parts
    try:
        ts = int(ts_str)
    except ValueError as exc:
        raise UnauthorizedError("Invalid service token timestamp") from exc

    if abs(time.time() - ts) > max_age_seconds:
        raise UnauthorizedError("Expired service token")

    expected_msg = f"{service_name}:{ts_str}".encode("utf-8")
    expected_sig = hmac.new(secret.encode("utf-8"), expected_msg, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(provided_sig, expected_sig):
        raise UnauthorizedError("Invalid service token signature")
    return service_name
