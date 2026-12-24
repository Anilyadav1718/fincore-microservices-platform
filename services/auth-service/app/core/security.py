"""Argon2id password hashing and strength validation."""

from __future__ import annotations

import re

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

from shared.common.exceptions import BadRequestError

_hasher = PasswordHasher(time_cost=2, memory_cost=65536, parallelism=2)
_DUMMY_HASH = _hasher.hash("FinCoreDummyPassword!123")


def validate_password_strength(password: str) -> None:
    """Enforce baseline password complexity rules."""
    if len(password) < 8 or len(password) > 128:
        raise BadRequestError("Password must be between 8 and 128 characters", code="WEAK_PASSWORD")
    if not re.search(r"[A-Z]", password) or not re.search(r"[a-z]", password) or not re.search(r"\d", password):
        raise BadRequestError(
            "Password must include uppercase, lowercase, and numeric characters",
            code="WEAK_PASSWORD",
        )


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _hasher.verify(password_hash, password)
    except VerifyMismatchError:
        return False


def dummy_verify(password: str) -> None:
    """Perform a constant-time dummy verification when user is not found."""
    verify_password(password, _DUMMY_HASH)
