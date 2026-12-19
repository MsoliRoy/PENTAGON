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
_SCOPES = [
    "oxcart.executive_overview.read",
    "oxcart.projects.read",
    "oxcart.work_items.read",
]
_TOKEN = "oxcart_at_" + "t" * 72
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


def _token_payload(
    scopes: list[str] | None = None,
    token: str = _TOKEN,
) -> dict[str, object]:
    return {
        "access_token": token,
        "token_type": "Bearer",
        "expires_in": 300,
        "scope": scopes if scopes is not None else _SCOPES,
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


def _assert_token_request(request: httpx.Request) -> None:
    payload = json.loads(request.content)
    assert payload == {
        "grant_type": "client_credentials",
        "client_id": _CLIENT_ID,
        "client_secret": _CLIENT_SECRET,
        "scopes": _SCOPES,
    }


@pytest.mark.asyncio
async def test_evidence_uses_exact_scope_bundle_strict_contract_and_fixed_paths(
    config: OxcartClientConfig,
) -> None:
    seen: list[tuple[str, str, str | None]] = []
    token_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal token_calls
        seen.append(
            (
                request.method,
                request.url.path,
                request.headers.get("authorization"),
            )
        )
        if request.url.path == "/api/v1/auth/service-token":
            token_calls += 1
            _assert_token_request(request)
            assert request.headers["x-correlation-id"] == "corr-123"
            return httpx.Response(200, json=_token_payload())

        assert request.headers["x-correlation-id"] == "corr-123"
        assert request.headers["authorization"] == f"Bearer {_TOKEN}"
        if request.url.path.endswith("/overview"):
            return httpx.Response(200, json=_overview())
        if request.url.path.endswith("/projects"):
            assert request.url.params["limit"] == "50"
            return httpx.Response(200, json=_projects())
        if request.url.path.endswith("/work-items"):
            assert request.url.params["limit"] == "50"
            return httpx.Response(200, json=_work_items())
        pytest.fail(f"Unexpected OXCART endpoint: {request.url.path}")

    async with OxcartReadOnlyClient(
        config, transport=httpx.MockTransport(handler)
    ) as client:
        evidence = await client.read_evidence(correlation_id="corr-123")

    assert token_calls == 1
    assert evidence.source == "oxcart"
    assert evidence.overview.tenant_id == UUID(_TENANT_ID)
    assert evidence.overview.organisation_id == UUID(_ORGANISATION_ID)
    assert evidence.overview.projects_total == 3
    assert len(evidence.projects) == 1
    assert len(evidence.work_items) == 1
    assert evidence.projects[0].name == "PENTAGON integration"
    assert evidence.work_items[0].title == "Implement read-only connector"
    assert isinstance(evidence.retrieved_at, datetime)
    assert seen == [
        ("POST", "/api/v1/auth/service-token", None),
        ("GET", "/api/v1/integrations/pentagon/v1/overview", f"Bearer {_TOKEN}"),
        ("GET", "/api/v1/integrations/pentagon/v1/projects", f"Bearer {_TOKEN}"),
        ("GET", "/api/v1/integrations/pentagon/v1/work-items", f"Bearer {_TOKEN}"),
    ]


@pytest.mark.asyncio
async def test_invalid_scope_bundle_fails_closed_before_resource_reads(
    config: OxcartClientConfig,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/service-token"):
            return httpx.Response(
                200,
                json=_token_payload(scopes=["oxcart.executive_overview.read"]),
            )
        pytest.fail("A resource read must not use an incomplete scope grant.")

    async with OxcartReadOnlyClient(
        config, transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(OxcartScopeNotGranted):
            await client.read_evidence()


@pytest.mark.asyncio
async def test_401_invalidates_token_and_retries_the_read_once(
    config: OxcartClientConfig,
) -> None:
    token_calls = 0
    overview_read_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal token_calls, overview_read_calls
        if request.url.path.endswith("/service-token"):
            token_calls += 1
            _assert_token_request(request)
            return httpx.Response(
                200,
                json=_token_payload(token="oxcart_at_" + str(token_calls) * 72),
            )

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
    assert token_calls == 2
    assert overview_read_calls == 2


@pytest.mark.asyncio
async def test_forbidden_response_is_sanitised(config: OxcartClientConfig) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/service-token"):
            return httpx.Response(200, json=_token_payload())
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
async def test_invalid_overview_fails_before_subsequent_resource_reads(
    config: OxcartClientConfig,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/service-token"):
            return httpx.Response(200, json=_token_payload())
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
async def test_unexpected_overview_fields_are_rejected_before_other_reads(
    config: OxcartClientConfig,
) -> None:
    payload = _overview()
    payload["unexpected_internal_field"] = "must not be accepted"

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/service-token"):
            return httpx.Response(200, json=_token_payload())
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
            return httpx.Response(200, json=_token_payload())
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
            return httpx.Response(200, json=_token_payload())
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
        correlation_id="test-oxcart-correlation",
    )
    _require_oxcart_workspace(context)

    other_workspace = context.model_copy(
        update={"workspace_id": UUID("d55f1e41-4bca-4e07-8ec0-2835014b5dc4")}
    )
    with pytest.raises(HTTPException) as error:
        _require_oxcart_workspace(other_workspace)
    assert error.value.status_code == 404


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("field", "bad_value"),
    [
        ("tenant_id", "00000000-0000-0000-0000-000000000001"),
        ("organisation_id", "00000000-0000-0000-0000-000000000002"),
    ],
)
async def test_overview_tenant_or_org_mismatch_fails_closed(field: str, bad_value: str) -> None:
    bound_config = OxcartClientConfig(
        base_url="https://oxcart.example.test",
        client_id=_CLIENT_ID,
        client_secret=_CLIENT_SECRET,
        timeout_seconds=5,
        expected_tenant_id=UUID(_TENANT_ID),
        expected_organisation_id=UUID(_ORGANISATION_ID),
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/auth/service-token":
            return httpx.Response(200, json=_token_payload())
        if request.url.path.endswith("/overview"):
            overview = _overview()
            overview[field] = bad_value
            return httpx.Response(200, json=overview)
        pytest.fail(f"Unexpected OXCART endpoint: {request.url.path}")

    async with OxcartReadOnlyClient(
        bound_config, transport=httpx.MockTransport(handler)
    ) as client:
        with pytest.raises(OxcartUpstreamUnavailable):
            await client.read_evidence()
