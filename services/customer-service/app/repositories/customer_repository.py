"""Data access repository for Customer Service."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.customer import Customer


class CustomerRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_id(self, customer_id: str) -> Customer | None:
        stmt = select(Customer).where(Customer.id == customer_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_auth_user_id(self, auth_user_id: str) -> Customer | None:
        stmt = select(Customer).where(Customer.auth_user_id == auth_user_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def get_by_email(self, email: str) -> Customer | None:
        stmt = select(Customer).where(Customer.email == email.lower())
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()

    async def create(
        self,
        *,
        auth_user_id: str,
        first_name: str,
        last_name: str,
        email: str,
        phone_number: str,
        date_of_birth: date | None,
    ) -> Customer:
        customer = Customer(
            auth_user_id=auth_user_id,
            first_name=first_name.strip(),
            last_name=last_name.strip(),
            email=email.lower(),
            phone_number=phone_number,
            date_of_birth=date_of_birth,
            status="ACTIVE",
        )
        self.session.add(customer)
        await self.session.flush()
        return customer
