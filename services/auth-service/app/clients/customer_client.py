"""Asynchronous HTTPX client for Auth -> Customer Service communication."""

from __future__ import annotations

import asyncio
import logging
from datetime import date
from typing import Any

import httpx

from app.core.config import get_settings
from shared.common.exceptions import BadRequestError, ServiceUnavailableError
from shared.common.logging import correlation_id_var
from shared.common.security import create_service_token

logger = logging.getLogger(__name__)


class CustomerClient:
    """Handles authenticated internal REST calls to Customer Service with retries & timeouts."""

    def __init__(self, base_url: str | None = None, timeout: float | None = None, max_retries: int | None = None) -> None:
        settings = get_settings()
        self.base_url = (base_url or settings.CUSTOMER_SERVICE_URL).rstrip("/")
        self.timeout = timeout or settings.CUSTOMER_SERVICE_TIMEOUT_SECONDS
        self.max_retries = max_retries if max_retries is not None else settings.CUSTOMER_SERVICE_MAX_RETRIES
        self.service_secret = settings.SERVICE_AUTH_SECRET
        self.service_name = settings.SERVICE_NAME

    async def create_customer_profile(
        self,
        *,
        auth_user_id: str,
        email: str,
        first_name: str,
        last_name: str,
        phone_number: str,
        date_of_birth: date | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "auth_user_id": auth_user_id,
            "email": email,
            "first_name": first_name,
            "last_name": last_name,
            "phone_number": phone_number,
        }
        if date_of_birth is not None:
            payload["date_of_birth"] = date_of_birth.isoformat()

        headers = {
            "X-Service-Token": create_service_token(self.service_name, self.service_secret),
            "X-Correlation-ID": correlation_id_var.get() or "",
        }

        last_exc: Exception | None = None
        async with httpx.AsyncClient(base_url=self.base_url, timeout=self.timeout) as client:
            for attempt in range(self.max_retries + 1):
                try:
                    resp = await client.post("/api/v1/customers", json=payload, headers=headers)
                    if resp.status_code in (200, 201):
                        return resp.json()
                    if 400 <= resp.status_code < 500:
                        logger.warning("Customer service rejected profile creation: status=%s", resp.status_code)
                        raise BadRequestError("Invalid customer profile data", code="INVALID_CUSTOMER_DATA")
                    logger.warning(
                        "Customer service returned %s on attempt %d/%d",
                        resp.status_code,
                        attempt + 1,
                        self.max_retries + 1,
                    )
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    last_exc = exc
                    logger.warning(
                        "Customer service call failed (%s) on attempt %d/%d",
                        type(exc).__name__,
                        attempt + 1,
                        self.max_retries + 1,
                    )
                if attempt < self.max_retries:
                    await asyncio.sleep(0.2 * (2**attempt))

        logger.error("Customer service unavailable after retries: %s", type(last_exc).__name__ if last_exc else "5xx")
        raise ServiceUnavailableError("Customer Service is temporarily unavailable. Please retry registration.")
