"""Configuration for Customer Service."""

from __future__ import annotations

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class CustomerSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    SERVICE_NAME: str = "customer-service"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = "sqlite+aiosqlite:///./customer_service.db"

    JWT_SECRET_KEY: str = "dev-only-jwt-secret-change-me-at-least-32-chars"
    JWT_ALGORITHM: str = "HS256"
    SERVICE_AUTH_SECRET: str = "dev-only-service-secret-change-me"

    CORS_ORIGINS: list[str] = ["http://localhost:3000"]


@lru_cache
def get_settings() -> CustomerSettings:
    return CustomerSettings()
