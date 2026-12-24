"""HTTP middleware for correlation IDs, request IDs, and structured access logs."""

from __future__ import annotations

import logging
import time
import uuid

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from shared.common.logging import correlation_id_var, request_id_var

logger = logging.getLogger("fincore.http")


class CorrelationMiddleware(BaseHTTPMiddleware):
    """Propagates X-Correlation-ID and generates X-Request-ID for every request."""

    async def dispatch(self, request: Request, call_next) -> Response:  # type: ignore[override]
        correlation_id = request.headers.get("X-Correlation-ID") or str(uuid.uuid4())
        request_id = str(uuid.uuid4())

        corr_token = correlation_id_var.set(correlation_id)
        req_token = request_id_var.set(request_id)
        start = time.perf_counter()
        try:
            response = await call_next(request)
            duration_ms = round((time.perf_counter() - start) * 1000, 2)
            response.headers["X-Correlation-ID"] = correlation_id
            response.headers["X-Request-ID"] = request_id
            logger.info(
                "HTTP %s %s -> %s (%.2fms)",
                request.method,
                request.url.path,
                response.status_code,
                duration_ms,
            )
            return response
        finally:
            correlation_id_var.reset(corr_token)
            request_id_var.reset(req_token)
