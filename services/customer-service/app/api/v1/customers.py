"""API v1 routes for Customer Service."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import CallerIdentity, get_authenticated_user, get_caller_identity, require_service_or_self
from app.db.session import get_db
from app.schemas.customer import CustomerCreateRequest, CustomerResponse, CustomerUpdateRequest
from app.services.customer_service import CustomerService

router = APIRouter(prefix="/api/v1/customers", tags=["Customers"])


@router.post("", response_model=CustomerResponse, status_code=status.HTTP_201_CREATED)
async def create_customer(
    payload: CustomerCreateRequest,
    response: Response,
    caller: CallerIdentity = Depends(get_caller_identity),
    db: AsyncSession = Depends(get_db),
) -> CustomerResponse:
    """Create a customer profile (idempotent by auth_user_id). Accepts internal service token or owning user."""
    require_service_or_self(caller, payload.auth_user_id)
    customer, created_new = await CustomerService(db).create_customer(payload)
    if not created_new:
        response.status_code = status.HTTP_200_OK
    return customer


@router.get("/me", response_model=CustomerResponse)
async def get_my_profile(
    caller: CallerIdentity = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
) -> CustomerResponse:
    """Retrieve the authenticated customer's own profile."""
    return await CustomerService(db).get_my_profile(caller.sub)


@router.patch("/me", response_model=CustomerResponse)
async def update_my_profile(
    payload: CustomerUpdateRequest,
    caller: CallerIdentity = Depends(get_authenticated_user),
    db: AsyncSession = Depends(get_db),
) -> CustomerResponse:
    """Partially update the authenticated customer's own profile."""
    return await CustomerService(db).update_my_profile(caller.sub, payload)


@router.get("/{customer_id}", response_model=CustomerResponse)
async def get_customer_by_id(
    customer_id: str,
    caller: CallerIdentity = Depends(get_caller_identity),
    db: AsyncSession = Depends(get_db),
) -> CustomerResponse:
    """Retrieve a customer profile by ID (own profile, ADMIN, SUPPORT, or internal service)."""
    return await CustomerService(db).get_customer_by_id(customer_id, caller_sub=caller.sub, caller_role=caller.role)
