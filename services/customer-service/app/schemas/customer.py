"""Pydantic v2 request and response schemas for Customer Service."""

from __future__ import annotations

import re
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


def _validate_phone(value: str) -> str:
    cleaned = re.sub(r"[\s-]", "", value)
    if not re.match(r"^\+?\d{7,15}$", cleaned):
        raise ValueError("Phone number must contain 7 to 15 digits with optional leading '+'")
    return cleaned


class CustomerCreateRequest(BaseModel):
    auth_user_id: str = Field(min_length=36, max_length=36)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    phone_number: str = Field(min_length=7, max_length=20)
    date_of_birth: date | None = None

    @field_validator("phone_number")
    @classmethod
    def check_phone(cls, v: str) -> str:
        return _validate_phone(v)


class CustomerUpdateRequest(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    phone_number: str | None = Field(default=None, min_length=7, max_length=20)
    date_of_birth: date | None = None

    @field_validator("phone_number")
    @classmethod
    def check_phone(cls, v: str | None) -> str | None:
        if v is None:
            return None
        return _validate_phone(v)


class CustomerResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    auth_user_id: str
    first_name: str
    last_name: str
    email: EmailStr
    phone_number: str
    date_of_birth: date | None
    status: str
    created_at: datetime
    updated_at: datetime
