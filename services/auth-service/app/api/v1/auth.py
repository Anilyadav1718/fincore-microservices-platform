"""API v1 routes for Authentication Service."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_customer_client
from app.clients.customer_client import CustomerClient
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import (
    LoginRequest,
    LogoutRequest,
    LogoutResponse,
    RefreshRequest,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
    UserMeResponse,
)
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/v1/auth", tags=["Authentication"])


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    db: AsyncSession = Depends(get_db),
    customer_client: CustomerClient = Depends(get_customer_client),
) -> RegisterResponse:
    """Register a new customer identity and coordinate profile creation."""
    return await AuthService(db, customer_client=customer_client).register(payload)


@router.post("/login", response_model=TokenResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Authenticate with email and password and receive JWT access + refresh tokens."""
    client_ip = request.client.host if request.client else "unknown"
    return await AuthService(db).login(payload, client_ip=client_ip)


@router.post("/refresh", response_model=TokenResponse)
async def refresh(
    payload: RefreshRequest,
    db: AsyncSession = Depends(get_db),
) -> TokenResponse:
    """Rotate a valid refresh token and return a new token pair."""
    return await AuthService(db).refresh(payload.refresh_token)


@router.post("/logout", response_model=LogoutResponse)
async def logout(
    payload: LogoutRequest,
    db: AsyncSession = Depends(get_db),
) -> LogoutResponse:
    """Revoke the provided refresh token."""
    await AuthService(db).logout(payload.refresh_token)
    return LogoutResponse()


@router.get("/me", response_model=UserMeResponse)
async def get_me(current_user: User = Depends(get_current_user)) -> UserMeResponse:
    """Return the authenticated user's identity metadata."""
    return UserMeResponse.model_validate(current_user)
