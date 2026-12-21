import json
import logging

import pytest
from httpx import ASGITransport, AsyncClient

from pentagon.api.app import create_app
from pentagon.core.config import settings
from pentagon.core.logging import JsonFormatter, correlation_id_var


def test_create_app_registers_engineering_router() -> None:
    app = create_app()
    expected_path = f"{settings.api_prefix}/engineering/metrics"
    engineering_routes = [
        route for route in app.routes if getattr(route, "path", None) == expected_path
    ]

    assert len(engineering_routes) == 1
    route = engineering_routes[0]
    assert "GET" in getattr(route, "methods", set())
    assert route.endpoint.__module__ == "pentagon.engineering.router"
    assert route.endpoint.__name__ == "read_engineering_metrics"


@pytest.mark.asyncio
async def test_api_sets_security_and_correlation_headers(caplog: pytest.LogCaptureFixture) -> None:
    app = create_app()
    with caplog.at_level(logging.INFO, logger="pentagon.api"):
        async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
            response = await client.get(
                "/health/live",
                params={"token": "do-not-log-this"},
                headers={"X-Correlation-ID": "corr-123"},
            )

    assert response.status_code == 200
    assert response.headers["x-correlation-id"] == "corr-123"
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["referrer-policy"] == "no-referrer"
    assert "camera=()" in response.headers["permissions-policy"]
    assert response.headers["cache-control"] == "no-store"

    records = [record for record in caplog.records if record.name == "pentagon.api"]
    assert records
    record = records[-1]
    assert record.correlation_id == "corr-123"
    assert record.method == "GET"
    assert record.path == "/health/live"
    assert record.status_code == 200
    assert isinstance(record.duration_ms, float)
    assert "do-not-log-this" not in record.getMessage()


@pytest.mark.asyncio
async def test_api_generates_correlation_id_when_missing() -> None:
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get("/health/live")

    assert response.status_code == 200
    assert response.headers.get("x-correlation-id")


@pytest.mark.asyncio
async def test_api_replaces_unsafe_correlation_id() -> None:
    app = create_app()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as client:
        response = await client.get(
            "/health/live",
            headers={"X-Correlation-ID": "bad value with spaces"},
        )

    generated = response.headers["x-correlation-id"]
    assert generated != "bad value with spaces"
    assert len(generated) == 32


def test_json_formatter_includes_correlation_and_bounded_fields() -> None:
    formatter = JsonFormatter("pentagon-test")
    record = logging.LogRecord(
        name="pentagon.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="http_request",
        args=(),
        exc_info=None,
    )
    record.correlation_id = "corr-abc"
    record.method = "POST"
    record.path = "/api/v1/objectives"
    record.status_code = 201
    record.duration_ms = 12.5
    record.secret = "must-not-be-serialised"

    token = correlation_id_var.set("ignored-when-record-has-id")
    try:
        rendered = json.loads(formatter.format(record))
    finally:
        correlation_id_var.reset(token)

    assert rendered == {
        "timestamp": rendered["timestamp"],
        "level": "INFO",
        "service": "pentagon-test",
        "logger": "pentagon.test",
        "message": "http_request",
        "correlation_id": "corr-abc",
        "method": "POST",
        "path": "/api/v1/objectives",
        "status_code": 201,
        "duration_ms": 12.5,
    }
    assert "secret" not in rendered
    assert rendered["timestamp"].endswith("Z")


def test_json_formatter_uses_context_correlation_id() -> None:
    formatter = JsonFormatter("pentagon-test")
    record = logging.LogRecord(
        name="pentagon.test",
        level=logging.INFO,
        pathname=__file__,
        lineno=1,
        msg="event",
        args=(),
        exc_info=None,
    )
    token = correlation_id_var.set("ctx-corr")
    try:
        rendered = json.loads(formatter.format(record))
    finally:
        correlation_id_var.reset(token)

    assert rendered["correlation_id"] == "ctx-corr"
