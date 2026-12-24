"""Structured JSON logging with PII masking and correlation context."""

from __future__ import annotations

import contextvars
import json
import logging
import re
import sys
from datetime import datetime, timezone
from typing import Any

correlation_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("correlation_id", default="")
request_id_var: contextvars.ContextVar[str] = contextvars.ContextVar("request_id", default="")

_EMAIL_RE = re.compile(r"([a-zA-Z0-9_.+-])[a-zA-Z0-9_.+-]*(@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)")
_PHONE_RE = re.compile(r"(\+?\d{0,3})[\s-]?\d{4,6}(\d{4})")
_SENSITIVE_KEYS = {"password", "password_hash", "token", "access_token", "refresh_token", "secret", "authorization"}


def mask_pii_text(value: str) -> str:
    """Mask email addresses and phone numbers in free-form log strings."""
    value = _EMAIL_RE.sub(r"\1***\2", value)
    value = _PHONE_RE.sub(r"\1******\2", value)
    return value


def sanitize_log_dict(data: dict[str, Any]) -> dict[str, Any]:
    """Redact sensitive keys and mask PII strings in structured log payloads."""
    cleaned: dict[str, Any] = {}
    for k, v in data.items():
        if k.lower() in _SENSITIVE_KEYS:
            cleaned[k] = "[REDACTED]"
        elif isinstance(v, dict):
            cleaned[k] = sanitize_log_dict(v)
        elif isinstance(v, str):
            cleaned[k] = mask_pii_text(v)
        else:
            cleaned[k] = v
    return cleaned


class JsonFormatter(logging.Formatter):
    """Formats log records as single-line JSON with service and trace metadata."""

    def __init__(self, service_name: str) -> None:
        super().__init__()
        self.service_name = service_name

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "service": self.service_name,
            "logger": record.name,
            "correlation_id": correlation_id_var.get() or None,
            "request_id": request_id_var.get() or None,
            "message": mask_pii_text(record.getMessage()),
        }
        extra = getattr(record, "extra_data", None)
        if isinstance(extra, dict):
            payload["context"] = sanitize_log_dict(extra)
        if record.exc_info and record.exc_info[0] is not None:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(service_name: str, level: str = "INFO") -> logging.Logger:
    """Configure root logger for structured JSON output to stdout."""
    root = logging.getLogger()
    root.handlers.clear()
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter(service_name=service_name))
    root.addHandler(handler)
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    return logging.getLogger(service_name)
