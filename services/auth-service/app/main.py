"""FastAPI application entrypoint for Authentication Service."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.health import router as health_router
from app.api.v1.auth import router as auth_router
from app.core.config import get_settings
from shared.common.exceptions import register_exception_handlers
from shared.common.logging import configure_logging
from shared.common.middleware import CorrelationMiddleware


def create_app() -> FastAPI:
    settings = get_settings()
    configure_logging(settings.SERVICE_NAME, settings.LOG_LEVEL)

    app = FastAPI(
        title="FinCore Authentication Service",
        version="1.0.0",
        description="Identity, registration, JWT lifecycle, and RBAC for FinCore.",
    )
    app.add_middleware(CorrelationMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )
    register_exception_handlers(app)

    app.include_router(health_router)
    app.include_router(auth_router)
    return app


app = create_app()
