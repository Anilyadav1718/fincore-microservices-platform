"""Configuration for Authentication Service."""

from __future__ import annotations

from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class AuthSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    SERVICE_NAME: str = "auth-service"
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"

    DATABASE_URL: str = "sqlite+aiosqlite:///./auth_service.db"

    JWT_SECRET_KEY: str = "dev-only-jwt-secret-change-me-at-least-32-chars"
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    SERVICE_AUTH_SECRET: str = "dev-only-service-secret-change-me"

    CUSTOMER_SERVICE_URL: str = "http://localhost:8002"
    CUSTOMER_SERVICE_TIMEOUT_SECONDS: float = 5.0
    CUSTOMER_SERVICE_MAX_RETRIES: int = 2

    CORS_ORIGINS: list[str] = ["http://localhost:3000"]
    LOGIN_RATE_LIMIT_MAX_ATTEMPTS: int = 10
    LOGIN_RATE_LIMIT_WINDOW_SECONDS: int = 60


@lru_cache
def get_settings() -> AuthSettings:
    return AuthSettings()
