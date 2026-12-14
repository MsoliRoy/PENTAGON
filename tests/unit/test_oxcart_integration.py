from __future__ import annotations

import json
from datetime import datetime
from uuid import UUID

import httpx
import pytest

from pentagon.integrations.oxcart_client import (
    OxcartClientConfig,
    OxcartReadOnlyClient,
    OxcartScopeNotGranted,
    OxcartUpstreamUnavailable,
)

_CLIENT_ID = "oxc_test_service_client"
_CLIENT_SECRET = "oxcart_cs_" + "s" * 64
_SCOPES = {
    "overview": "oxcart.executive_overview.read",
    "projects": "oxcart.projects.read",
    "work_items": "oxcart.work_items.read",
}
_TOKEN_BY_SCOPE = {
    scope: "oxcart_at_" + (str(index) * 72)
    for index, scope in enumerate(_SCOPES.values(), start=1)
}
_TENANT_ID = "4d9be24d-19ad-4f4a-8d6b-0a9f55391c74"
_ORGANISATION_ID = "c7e868d5-10ed-4f8a-a640-2ae0c596f729"


@pytest.fixture
def config() -> OxcartClientConfig:
    return OxcartClientConfig(
        base_url="https://oxcart.example.test",
        client_id=_CLIENT_ID,
        client_secret=_CLIENT_SECRET,
        timeout_seconds=5,
    )


def _token_payload(scope: str, token: str | None = None) -> dict[str, object]:
    return {
        "access_token": token or _TOKEN_BY_SCOPE[scope],
        "token_type": "Bearer",
        "expires_in": 300,
        "scope": [scope],
    }


def _overview() -> dict[str, object]:
    return {
        "source": "oxcart",
        "tenant_id": _TENANT_ID,
        "organisation_id": _ORGANISATION_ID,
        "generated_at": "2026-12-14T08:00:00Z",
        "projects_total": 3,
        "projects_by_status": {"active": 2, "completed": 1},
        "work_items_total": 8,
        "work_items_by_status": {"open": 5, "done": 3},
        "work_items_by_priority": {"high": 2, "normal": 6},
    }


def _projects() -> list[dict[str, object]]:
    return [
        {
            "id": "e2b07046-1679-48e3-9c2d-dc6a44f61d3c",
            "name": "PENTAGON integration",
            "status": "active",
            "priority": "high",
            "created_at": "2026-12-10T08:00:00Z",
            "updated_at": "2026-12-13T08:00:00Z",
        }
    ]


def _work_items() -> list[dict[str, object]]:
    return [
        {
            "id": "66b9db09-504c-4d2e-8105-733f8f4ab9f7",
            "title": "Implement read-only connector",
            "work_type": "integration",
            "status": "in_progress",
            "priority": "high",
            "project_id": "e2b07046-1679-48e3-9c2d-dc6a44f61d3c",
            "created_at": "2026-12-12T08:00:00Z",
        }
    ]


def _token_scope(request: httpx.Request) -> str:
    payload = json.loads(request.content)
    assert payload["grant_type"] == "client_credentials"
    assert payload["client_id"] == _CLIENT_ID
    assert payload["client_secret"] == _CLIENT_SECRET
    scopes = payload["scopes"]
    assert isinstance(scopes, list) and len(scopes) == 1
    return scopes[0]


@pytest.mark.asyncio
async def test_evidence_uses_exact_scopes_strict_contract_and_fixed_read_paths(
    config: OxcartClientConfig,
) -> None:
    seen: list[tuple[str, str, str | None]] = []
    token_requests: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(
            (
                request.method,
                request.url.path,
                request.headers.get("authorization"),
            )
        )
        if request.url.path == "/api/v1/auth/service-token":
            scope = _token_scope(request)
            token_requests.append(scope)
            assert request.headers["x-correlation-id"] == "corr-123"
            return httpx.Response(200, json=_token_payload(scope))

        assert request.headers["x-correlation-id"] == "corr-123"
        if request.url.path.endswith("/overview"):
            assert request.headers["authorization"] == (
                f"Bearer {_TOKEN_BY_SCOPE[_SCOPES['overview']]}"
            )
            return httpx.Response(200, json=_overview())
        if request.url.path.endswith("/projects"):
            assert request.headers["authorization"] == (
                f"Bearer {_TOKEN_BY_SCOPE[_SCOPES['projects']]}"
            )
            assert request.url.params["limit"] == "50"
            return httpx.Response(200, json=_projects())
        if request.url.path.endswith("/work-items"):
            assert request.headers["authorization"] == (
                f"Bearer {_TOKEN_BY_SCOPE[_SCOPES['work_items']]}"
            )
            assert request.url.params["limit"] == "50"
            return httpx.Response(200, json=_work_items())
        pytest.fail(f"Unexpected OXCART endpoint: {request.url.path}")

    async with OxcartReadOnlyClient(
        config, transport=httpx.MockTransport(handler)
    ) as client:
        evidence = await client.read_evidence(correlation_id="corr-123")

    assert evidence.source == "oxcart"
    assert evidence.overview.tenant_id == UUID(_TENANT_ID)
    assert evidence.overview.organisation_id == UUID(_ORGANISATION_ID)
    assert evidence.overview.projects_total == 3
    assert len(evidence.projects) == 1
    assert len(evidence.work_items) == 1
    assert evidence.projects[0].name == "PENTAGON integration"
    assert evidence.work_items[0].title == "Implement read-only connector"
    assert isinstance(evidence.retrieved_at, datetime)
    assert set(token_requests) == set(_SCOPES.values())
    assert seen == [
        ("POST", "/api/v1/auth/service-token", None),
        ("GET", "/api/v1/integrations/pentagon/v1/overview",
         f"Bearer {_TOKEN_BY_SCOPE[_SCOPES['overview']]}"),
        ("POST", "/api/v1/auth/service-token", None),
        ("GET", "/api/v1/integrations/pentagon/v1/projects",
         f"Bearer {_TOKEN_BY_SCOPE[_SCOPES['projects']]}"),
        ("POST", "/api/v1/auth/service-token", None),
        ("GET", "/api/v1/integrations/pentagon/v1/work-items",
         f"Bearer {_TOKEN_BY_SCOPE[_SCOPES['work_items']]}"),
    ]


@pytest.mark.asyncio
async def test_scope_mismatch_fails_closed_before_resource_read(
    config: OxcartClientConfig,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/service-token"):
            return httpx.Response(
                200,
                json=_token_payload(_SCOPES["projects"]),
            )
        pytest.fail("A resource read must not use a token with the wrong scope.")

    async with OxcartReadOnlyClient(
        config, transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(OxcartScopeNotGranted):
            await client.read_evidence()


@pytest.mark.asyncio
async def test_401_invalidates_token_and_retries_the_read_once(
    config: OxcartClientConfig,
) -> None:
    overview_token_calls = 0
    overview_read_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal overview_token_calls, overview_read_calls
        if request.url.path.endswith("/service-token"):
            scope = _token_scope(request)
            if scope == _SCOPES["overview"]:
                overview_token_calls += 1
                return httpx.Response(
                    200,
                    json=_token_payload(
                        scope,
                        token="oxcart_at_" + str(overview_token_calls) * 72,
                    ),
                )
            return httpx.Response(200, json=_token_payload(scope))

        if request.url.path.endswith("/overview"):
            overview_read_calls += 1
            if overview_read_calls == 1:
                return httpx.Response(401, json={"detail": "do not expose"})
            return httpx.Response(200, json=_overview())
        if request.url.path.endswith("/projects"):
            return httpx.Response(200, json=_projects())
        if request.url.path.endswith("/work-items"):
            return httpx.Response(200, json=_work_items())
        pytest.fail(f"Unexpected OXCART endpoint: {request.url.path}")

    async with OxcartReadOnlyClient(
        config, transport=httpx.MockTransport(handler)
    ) as client:
        evidence = await client.read_evidence()

    assert evidence.overview.projects_total == 3
    assert overview_token_calls == 2
    assert overview_read_calls == 2


@pytest.mark.asyncio
async def test_forbidden_response_is_sanitised(config: OxcartClientConfig) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/service-token"):
            scope = _token_scope(request)
            return httpx.Response(200, json=_token_payload(scope))
        return httpx.Response(
            403,
            json={"detail": "internal tenant lookup information"},
        )

    async with OxcartReadOnlyClient(
        config, transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(OxcartScopeNotGranted) as error:
            await client.read_evidence()
    assert "internal tenant lookup information" not in str(error.value)


@pytest.mark.asyncio
async def test_invalid_resource_payload_fails_closed(config: OxcartClientConfig) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/service-token"):
            scope = _token_scope(request)
            return httpx.Response(200, json=_token_payload(scope))
        if request.url.path.endswith("/overview"):
            payload = _overview()
            payload["projects_total"] = -1
            return httpx.Response(200, json=payload)
        pytest.fail("Project/work-item reads must not follow an invalid overview.")

    async with OxcartReadOnlyClient(
        config, transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(OxcartUpstreamUnavailable):
            await client.read_evidence()


@pytest.mark.asyncio
async def test_unexpected_payload_fields_are_rejected(config: OxcartClientConfig) -> None:
    payload = _overview()
    payload["unexpected_internal_field"] = "must not be accepted"

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/service-token"):
            scope = _token_scope(request)
            return httpx.Response(200, json=_token_payload(scope))
        return httpx.Response(200, json=payload)

    async with OxcartReadOnlyClient(
        config, transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(OxcartUpstreamUnavailable):
            await client.read_evidence()


@pytest.mark.asyncio
async def test_oversized_resource_response_is_rejected(config: OxcartClientConfig) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/service-token"):
            scope = _token_scope(request)
            return httpx.Response(200, json=_token_payload(scope))
        return httpx.Response(200, content=b" " * (1_048_577))

    async with OxcartReadOnlyClient(
        config, transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(OxcartUpstreamUnavailable):
            await client.read_evidence()


@pytest.mark.asyncio
async def test_redirect_is_not_followed(config: OxcartClientConfig) -> None:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith("/service-token"):
            scope = _token_scope(request)
            return httpx.Response(200, json=_token_payload(scope))
        return httpx.Response(
            302,
            headers={"Location": "https://attacker.invalid/"},
        )

    async with OxcartReadOnlyClient(
        config, transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(OxcartUpstreamUnavailable):
            await client.read_evidence()

    assert len(requests) == 2
    assert requests[-1].url.host == "oxcart.example.test"


def test_client_rejects_non_origin_base_urls(config: OxcartClientConfig) -> None:
    for value in (
        "https://user:password@oxcart.example.test",
        "https://oxcart.example.test/path",
        "https://oxcart.example.test/?token=unsafe",
        "file:///etc/passwd",
    ):
        with pytest.raises(ValueError):
            OxcartReadOnlyClient(
                OxcartClientConfig(
                    base_url=value,
                    client_id=config.client_id,
                    client_secret=config.client_secret,
                )
            )


def test_oxcart_workspace_access_is_bound_to_the_configured_workspace(monkeypatch) -> None:
    from fastapi import HTTPException

    from pentagon.core.config import settings
    from pentagon.core.request_context import RequestContext
    from pentagon.integrations.router import _require_oxcart_workspace

    approved_workspace = UUID("8d139db0-8256-4f52-9f16-0e8f3fb9bb17")
    monkeypatch.setattr(settings, "pentagon_oxcart_workspace_id", approved_workspace)

    context = RequestContext(
        user_id=UUID("e475f7b6-f516-4ad6-9fc2-5a438039defb"),
        organisation_id=UUID("e65dc512-c036-4f3c-b23b-26cdd9ff1784"),
        workspace_id=approved_workspace,
        organisation_role="owner",
        workspace_role="owner",
        permissions=frozenset({"integration.read"}),
    )
    _require_oxcart_workspace(context)

    other_workspace = context.model_copy(
        update={"workspace_id": UUID("d55f1e41-4bca-4e07-8ec0-2835014b5dc4")}
    )
    with pytest.raises(HTTPException) as error:
        _require_oxcart_workspace(other_workspace)
    assert error.value.status_code == 404
