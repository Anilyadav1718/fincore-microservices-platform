"""Business logic for Authentication Service."""

from __future__ import annotations

import logging
import time
import uuid
from collections import defaultdict
from datetime import datetime, timedelta, timezone

from sqlalchemy.ext.asyncio import AsyncSession

from app.clients.customer_client import CustomerClient
from app.core.config import get_settings
from app.core.security import dummy_verify, hash_password, validate_password_strength, verify_password
from app.models.user import User
from app.repositories.user_repository import UserRepository
from app.schemas.auth import LoginRequest, RegisterRequest, RegisterResponse, TokenResponse
from shared.common.exceptions import ConflictError, ForbiddenError, TooManyRequestsError, UnauthorizedError
from shared.common.security import create_jwt_token, decode_jwt_token

logger = logging.getLogger(__name__)

# Simple in-memory sliding-window rate limiter per email/IP for login protection
_login_attempts: dict[str, list[float]] = defaultdict(list)


def _check_login_rate_limit(key: str, max_attempts: int, window_seconds: int) -> None:
    now = time.time()
    recent = [ts for ts in _login_attempts[key] if now - ts < window_seconds]
    _login_attempts[key] = recent
    if len(recent) >= max_attempts:
        raise TooManyRequestsError("Too many login attempts. Please try again later.")
    _login_attempts[key].append(now)


class AuthService:
    def __init__(self, session: AsyncSession, customer_client: CustomerClient | None = None) -> None:
        self.session = session
        self.repo = UserRepository(session)
        self.customer_client = customer_client or CustomerClient()
        self.settings = get_settings()

    async def _issue_token_pair(self, user: User, family_id: str | None = None) -> TokenResponse:
        token_family = family_id or str(uuid.uuid4())
        access_ttl = timedelta(minutes=self.settings.JWT_ACCESS_TOKEN_EXPIRE_MINUTES)
        refresh_ttl = timedelta(days=self.settings.JWT_REFRESH_TOKEN_EXPIRE_DAYS)

        access_token, _, _ = create_jwt_token(
            subject=user.id,
            role=user.role,
            token_type="access",
            secret_key=self.settings.JWT_SECRET_KEY,
            algorithm=self.settings.JWT_ALGORITHM,
            expires_delta=access_ttl,
        )
        refresh_token, refresh_jti, refresh_exp = create_jwt_token(
            subject=user.id,
            role=user.role,
            token_type="refresh",
            secret_key=self.settings.JWT_SECRET_KEY,
            algorithm=self.settings.JWT_ALGORITHM,
            expires_delta=refresh_ttl,
        )
        await self.repo.save_refresh_token(
            user_id=user.id,
            token_jti=refresh_jti,
            token_family_id=token_family,
            expires_at=refresh_exp,
        )
        return TokenResponse(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=int(access_ttl.total_seconds()),
        )

    async def register(self, req: RegisterRequest) -> RegisterResponse:
        validate_password_strength(req.password)
        existing = await self.repo.get_by_email(req.email)

        if existing is not None:
            if existing.registration_status == "ACTIVE":
                raise ConflictError("An account with this email already exists", code="EMAIL_EXISTS")
            # Partial registration recovery: allow retry if password matches pending identity
            if not verify_password(req.password, existing.password_hash):
                raise ConflictError("An account with this email already exists", code="EMAIL_EXISTS")
            user = existing
            logger.info("Retrying partial registration for user_id=%s", user.id)
        else:
            pw_hash = hash_password(req.password)
            user = await self.repo.create_user(email=req.email, password_hash=pw_hash, role="CUSTOMER")
            await self.session.commit()

        # Coordinate profile creation with Customer Service (outside DB transaction)
        customer_data = await self.customer_client.create_customer_profile(
            auth_user_id=user.id,
            email=user.email,
            first_name=req.first_name,
            last_name=req.last_name,
            phone_number=req.phone_number,
            date_of_birth=req.date_of_birth,
        )

        user.registration_status = "ACTIVE"
        tokens = await self._issue_token_pair(user)
        await self.session.commit()

        return RegisterResponse(
            user_id=user.id,
            customer_id=customer_data["id"],
            email=user.email,
            role=user.role,
            registration_status=user.registration_status,
            access_token=tokens.access_token,
            refresh_token=tokens.refresh_token,
        )

    async def login(self, req: LoginRequest, client_ip: str = "unknown") -> TokenResponse:
        _check_login_rate_limit(
            f"{req.email.lower()}:{client_ip}",
            self.settings.LOGIN_RATE_LIMIT_MAX_ATTEMPTS,
            self.settings.LOGIN_RATE_LIMIT_WINDOW_SECONDS,
        )
        user = await self.repo.get_by_email(req.email)
        if user is None:
            dummy_verify(req.password)
            raise UnauthorizedError("Invalid email or password", code="INVALID_CREDENTIALS")

        if not verify_password(req.password, user.password_hash):
            raise UnauthorizedError("Invalid email or password", code="INVALID_CREDENTIALS")

        if not user.is_active:
            raise ForbiddenError("Account is inactive", code="ACCOUNT_INACTIVE")

        if user.registration_status != "ACTIVE":
            raise ForbiddenError("Registration is incomplete. Please complete registration.", code="REGISTRATION_INCOMPLETE")

        tokens = await self._issue_token_pair(user)
        await self.session.commit()
        return tokens

    async def refresh(self, refresh_token_str: str) -> TokenResponse:
        payload = decode_jwt_token(
            refresh_token_str,
            secret_key=self.settings.JWT_SECRET_KEY,
            algorithm=self.settings.JWT_ALGORITHM,
            expected_type="refresh",
        )
        jti = payload["jti"]
        stored = await self.repo.get_refresh_token(jti)
        if stored is None:
            raise UnauthorizedError("Refresh token not recognized", code="INVALID_REFRESH_TOKEN")

        if stored.revoked_at is not None:
            # Token reuse detected -> revoke entire family
            logger.warning("Refresh token reuse detected for user_id=%s family=%s", stored.user_id, stored.token_family_id)
            await self.repo.revoke_token_family(stored.token_family_id)
            await self.session.commit()
            raise UnauthorizedError("Refresh token has been revoked", code="TOKEN_REVOKED")

        exp = stored.expires_at
        if exp.tzinfo is None:
            exp = exp.replace(tzinfo=timezone.utc)
        if exp <= datetime.now(timezone.utc):
            raise UnauthorizedError("Refresh token expired", code="TOKEN_EXPIRED")

        user = await self.repo.get_by_id(stored.user_id)
        if user is None or not user.is_active:
            raise UnauthorizedError("Account unavailable", code="ACCOUNT_INACTIVE")

        stored.revoked_at = datetime.now(timezone.utc)
        new_tokens = await self._issue_token_pair(user, family_id=stored.token_family_id)
        new_payload = decode_jwt_token(
            new_tokens.refresh_token,
            secret_key=self.settings.JWT_SECRET_KEY,
            algorithm=self.settings.JWT_ALGORITHM,
            expected_type="refresh",
        )
        stored.replaced_by_jti = new_payload["jti"]
        await self.session.commit()
        return new_tokens

    async def logout(self, refresh_token_str: str) -> None:
        payload = decode_jwt_token(
            refresh_token_str,
            secret_key=self.settings.JWT_SECRET_KEY,
            algorithm=self.settings.JWT_ALGORITHM,
            expected_type="refresh",
        )
        stored = await self.repo.get_refresh_token(payload["jti"])
        if stored is not None and stored.revoked_at is None:
            stored.revoked_at = datetime.now(timezone.utc)
            await self.session.commit()
