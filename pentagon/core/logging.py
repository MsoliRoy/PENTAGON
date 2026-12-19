import json
import logging
import os
import sys
from contextvars import ContextVar
from datetime import UTC, datetime
from typing import Any

correlation_id_var: ContextVar[str | None] = ContextVar("correlation_id", default=None)

_EXTRA_FIELDS = (
    "event",
    "method",
    "path",
    "status_code",
    "duration_ms",
    "organisation_id",
    "workspace_id",
    "user_id",
    "worker_instance_id",
    "run_id",
    "worker_id",
)


class JsonFormatter(logging.Formatter):
    """Render one JSON object per log record without serialising arbitrary record data."""

    def __init__(self, service: str) -> None:
        super().__init__()
        self.service = service

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC)
            .isoformat()
            .replace("+00:00", "Z"),
            "level": record.levelname,
            "service": self.service,
            "logger": record.name,
            "message": record.getMessage(),
        }
        correlation_id = getattr(record, "correlation_id", None) or correlation_id_var.get()
        if correlation_id:
            payload["correlation_id"] = correlation_id
        for field in _EXTRA_FIELDS:
            value = getattr(record, field, None)
            if value is not None:
                payload[field] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)[:4000]
        return json.dumps(payload, default=str, separators=(",", ":"))


def configure_logging(
    *,
    service: str,
    level: str | int | None = None,
    disable_uvicorn_access: bool = False,
) -> None:
    """Configure root JSON logging for a process entrypoint.

    Application code must never log request bodies, headers, credentials or tokens.
    """
    root = logging.getLogger()
    if not any(getattr(handler, "_pentagon_json", False) for handler in root.handlers):
        handler = logging.StreamHandler(sys.stderr)
        handler.setFormatter(JsonFormatter(service))
        handler._pentagon_json = True  # type: ignore[attr-defined]
        root.addHandler(handler)
    configured_level = level if level is not None else os.getenv("PENTAGON_LOG_LEVEL", "INFO")
    if isinstance(configured_level, str):
        configured_level = configured_level.upper()
    root.setLevel(configured_level)

    if disable_uvicorn_access:
        # Disable uvicorn's plain-text access log (which includes query strings).
        # The API middleware logs a bounded structured request record instead.
        access_logger = logging.getLogger("uvicorn.access")
        access_logger.handlers.clear()
        access_logger.propagate = False
        access_logger.disabled = True
        for name in ("uvicorn", "uvicorn.error"):
            uvicorn_logger = logging.getLogger(name)
            uvicorn_logger.handlers.clear()
            uvicorn_logger.propagate = True
