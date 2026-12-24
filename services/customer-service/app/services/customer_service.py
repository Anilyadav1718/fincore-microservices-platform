"""Business logic for Customer Service."""

from __future__ import annotations

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.customer import Customer
from app.repositories.customer_repository import CustomerRepository
from app.schemas.customer import CustomerCreateRequest, CustomerResponse, CustomerUpdateRequest
from shared.common.exceptions import ConflictError, ForbiddenError, NotFoundError
from shared.common.security import Role


class CustomerService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = CustomerRepository(session)

    async def create_customer(self, req: CustomerCreateRequest) -> tuple[CustomerResponse, bool]:
        """Idempotently create a customer profile; returns (response, created_new)."""
        existing_by_auth = await self.repo.get_by_auth_user_id(req.auth_user_id)
        if existing_by_auth is not None:
            return CustomerResponse.model_validate(existing_by_auth), False

        existing_by_email = await self.repo.get_by_email(req.email)
        if existing_by_email is not None:
            raise ConflictError("Customer with this email already exists", code="CUSTOMER_EMAIL_EXISTS")

        try:
            customer = await self.repo.create(
                auth_user_id=req.auth_user_id,
                first_name=req.first_name,
                last_name=req.last_name,
                email=req.email,
                phone_number=req.phone_number,
                date_of_birth=req.date_of_birth,
            )
            await self.session.commit()
            await self.session.refresh(customer)
            return CustomerResponse.model_validate(customer), True
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError("Customer profile constraint violation", code="CUSTOMER_CONFLICT") from exc

    async def get_my_profile(self, auth_user_id: str) -> CustomerResponse:
        customer = await self.repo.get_by_auth_user_id(auth_user_id)
        if customer is None:
            raise NotFoundError("Customer profile not found", code="CUSTOMER_NOT_FOUND")
        return CustomerResponse.model_validate(customer)

    async def get_customer_by_id(self, customer_id: str, *, caller_sub: str, caller_role: str) -> CustomerResponse:
        customer = await self.repo.get_by_id(customer_id)
        if customer is None:
            raise NotFoundError("Customer profile not found", code="CUSTOMER_NOT_FOUND")

        if caller_role not in (Role.ADMIN.value, Role.SUPPORT.value, Role.INTERNAL_SERVICE.value):
            if customer.auth_user_id != caller_sub:
                raise ForbiddenError("You are not authorized to access this customer profile")

        return CustomerResponse.model_validate(customer)

    async def update_my_profile(self, auth_user_id: str, req: CustomerUpdateRequest) -> CustomerResponse:
        customer: Customer | None = await self.repo.get_by_auth_user_id(auth_user_id)
        if customer is None:
            raise NotFoundError("Customer profile not found", code="CUSTOMER_NOT_FOUND")

        updates = req.model_dump(exclude_unset=True)
        for field, value in updates.items():
            if isinstance(value, str):
                value = value.strip()
            setattr(customer, field, value)

        await self.session.commit()
        await self.session.refresh(customer)
        return CustomerResponse.model_validate(customer)
