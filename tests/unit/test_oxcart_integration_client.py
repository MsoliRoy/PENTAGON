import json
from uuid import UUID

import httpx
import pytest
from pydantic import ValidationError

from pentagon.core.config import Settings
from pentagon.integrations.oxcart import (
    OxcartAuthenticationError,
    OxcartClient,
    OxcartNotConfiguredError,
    OxcartPermissionError,
    OxcartProtocolError,
    OxcartUnavailableError,
)

_TENANT_ID = "7f5c2b7e-6c2c-4f08-a7c4-9b84f1f45c20"
_ORGANISATION_ID = "6a79bb62-4f89-4d52-a5b2-3d3dd1d1a2c9"


def _configuration(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "environment": "development",
        "oxcart_base_url": "http://localhost:8000/api/v1",
        "oxcart_client_id": "oxc_" + "a" * 30,
        "oxcart_client_secret": "oxcart_cs_" + "s" * 48,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def _overview() -> dict[str, object]:
    return {
        "source": "oxcart",
        "tenant_id": _TENANT_ID,
        "organisation_id": _ORGANISATION_ID,
        "generated_at": "2026-12-14T00:00:00Z",
        "projects_total": 2,
        "projects_by_status": {"active": 2},
        "work_items_total": 3,
        "work_items_by_status": {"queued": 1, "in_progress": 2},
        "work_items_by_priority": {"high": 1, "normal": 2},
    }


def _token_response(scope: str, token: str = "oxcart_at_" + "t" * 64) -> dict[str, object]:
    return {
        "access_token": token,
        "token_type": "Bearer",
        "expires_in": 300,
        "scope": [scope],
    }


@pytest.mark.asyncio
async def test_overview_uses_client_credentials_and_caches_short_lived_token() -> None:
    requests: list[httpx.Request] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith("/auth/service-token"):
            body = json.loads(request.content)
            assert body["grant_type"] == "client_credentials"
            assert body["client_id"].startswith("oxc_")
            assert body["scopes"] == ["oxcart.executive_overview.read"]
            return httpx.Response(200, json=_token_response(body["scopes"][0]))
        assert request.url.path.endswith("/integrations/pentagon/v1/overview")
        assert request.headers["authorization"] == f"Bearer {'oxcart_at_' + 't' * 64}"
        return httpx.Response(200, json=_overview())

    async with OxcartClient(
        _configuration(), transport=httpx.MockTransport(handler)
    ) as client:
        first = await client.executive_overview()
        second = await client.executive_overview()

    assert first.projects_total == 2
    assert first.tenant_id == UUID(_TENANT_ID)
    assert second.work_items_total == 3
    assert sum(request.url.path.endswith("/auth/service-token") for request in requests) == 1


@pytest.mark.asyncio
async def test_401_invalidates_token_and_retries_read_once() -> None:
    token_calls = 0
    read_calls = 0

    async def handler(request: httpx.Request) -> httpx.Response:
        nonlocal token_calls, read_calls
        if request.url.path.endswith("/auth/service-token"):
            token_calls += 1
            return httpx.Response(
                200,
                json=_token_response(
                    "oxcart.executive_overview.read",
                    token="oxcart_at_" + str(token_calls) * 64,
                ),
            )
        read_calls += 1
        if read_calls == 1:
            return httpx.Response(401, json={"detail": "do not expose"})
        return httpx.Response(200, json=_overview())

    async with OxcartClient(
        _configuration(), transport=httpx.MockTransport(handler)
    ) as client:
        result = await client.executive_overview()

    assert result.projects_total == 2
    assert token_calls == 2
    assert read_calls == 2


@pytest.mark.asyncio
async def test_scope_mismatch_in_token_response_fails_closed() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json=_token_response("oxcart.projects.read"),
        )

    async with OxcartClient(
        _configuration(), transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(OxcartProtocolError):
            await client.executive_overview()


@pytest.mark.asyncio
async def test_forbidden_response_is_sanitised() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/auth/service-token"):
            return httpx.Response(
                200,
                json=_token_response("oxcart.projects.read"),
            )
        return httpx.Response(403, json={"detail": "secret or internal details"})

    async with OxcartClient(
        _configuration(), transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(OxcartPermissionError) as error:
            await client.projects()
    assert "secret or internal details" not in str(error.value)


@pytest.mark.asyncio
async def test_invalid_response_schema_is_rejected() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/auth/service-token"):
            return httpx.Response(
                200,
                json=_token_response("oxcart.executive_overview.read"),
            )
        return httpx.Response(200, json={**_overview(), "ledger_balance": 1000000})

    async with OxcartClient(
        _configuration(), transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(OxcartProtocolError):
            await client.executive_overview()


def test_connector_must_be_configured_as_a_complete_set() -> None:
    with pytest.raises(ValidationError):
        _configuration(oxcart_client_secret=None)


def test_production_connector_rejects_plain_http() -> None:
    with pytest.raises(ValidationError):
        _configuration(
            environment="production",
            oxcart_base_url="http://oxcart.internal/api/v1",
        )


def test_unconfigured_connector_is_not_usable() -> None:
    configuration = Settings(_env_file=None, environment="development")
    with pytest.raises(OxcartNotConfiguredError):
        OxcartClient(configuration)


@pytest.mark.asyncio
async def test_project_metadata_is_typed_and_limit_is_forwarded() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/auth/service-token"):
            return httpx.Response(
                200,
                json=_token_response("oxcart.projects.read"),
            )
        assert request.url.path.endswith("/integrations/pentagon/v1/projects")
        assert request.url.params.get("limit") == "7"
        return httpx.Response(
            200,
            json=[
                {
                    "id": "6a79bb62-4f89-4d52-a5b2-3d3dd1d1a2c9",
                    "name": "Portfolio migration",
                    "status": "active",
                    "priority": "high",
                    "created_at": "2026-12-01T00:00:00Z",
                    "updated_at": "2026-12-14T00:00:00Z",
                }
            ],
        )

    async with OxcartClient(
        _configuration(), transport=httpx.MockTransport(handler)
    ) as client:
        projects = await client.projects(limit=7)

    assert len(projects) == 1
    assert projects[0].name == "Portfolio migration"


@pytest.mark.asyncio
async def test_redirect_is_not_followed() -> None:
    requests: list[httpx.Request] = []

    async def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith("/auth/service-token"):
            return httpx.Response(
                200,
                json=_token_response("oxcart.executive_overview.read"),
            )
        return httpx.Response(302, headers={"Location": "https://attacker.invalid/"})

    async with OxcartClient(
        _configuration(), transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(OxcartUnavailableError):
            await client.executive_overview()

    assert len(requests) == 2
    assert requests[-1].url.host == "localhost"


@pytest.mark.asyncio
async def test_oversized_read_response_is_rejected() -> None:
    async def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/auth/service-token"):
            return httpx.Response(
                200,
                json=_token_response("oxcart.executive_overview.read"),
            )
        return httpx.Response(200, content=b" " * (1_048_577))

    async with OxcartClient(
        _configuration(), transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(OxcartProtocolError):
            await client.executive_overview()


def test_project_and_work_item_limits_are_bounded() -> None:
    configuration = _configuration()

    async def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(500)

    async def run_checks() -> None:
        async with OxcartClient(
            configuration, transport=httpx.MockTransport(handler)
        ) as client:
            with pytest.raises(ValueError):
                await client.projects(limit=101)
            with pytest.raises(ValueError):
                await client.work_items(limit=0)

    import asyncio

    asyncio.run(run_checks())
