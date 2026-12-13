from __future__ import annotations

import json
from datetime import datetime
from uuid import UUID

import httpx
import pytest

from pentagon.integrations.oxcart_client import (
    OxcartClientConfig,
    OxcartIntegrationError,
    OxcartReadOnlyClient,
    OxcartScopeNotGranted,
    OxcartUpstreamUnavailable,
)

_CLIENT_ID = "oxc_test_service_client"
_CLIENT_SECRET = "oxcart_cs_" + "s" * 64
_TOKEN = "oxcart_at_" + "a" * 72
_SCOPES = [
    "oxcart.executive_overview.read",
    "oxcart.projects.read",
    "oxcart.work_items.read",
]


@pytest.fixture
def config() -> OxcartClientConfig:
    return OxcartClientConfig(
        base_url="https://oxcart.example.test",
        client_id=_CLIENT_ID,
        client_secret=_CLIENT_SECRET,
        timeout_seconds=5,
    )


@pytest.mark.asyncio
async def test_evidence_read_uses_client_credentials_and_only_fixed_read_paths(
    config: OxcartClientConfig,
) -> None:
    seen: list[tuple[str, str, str | None]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(
            (
                request.method,
                request.url.path,
                request.headers.get("authorization"),
            )
        )
        if request.url.path == "/api/v1/auth/service-token":
            assert request.method == "POST"
            assert json.loads(request.content) == {
                "grant_type": "client_credentials",
                "client_id": _CLIENT_ID,
                "client_secret": _CLIENT_SECRET,
                "scopes": _SCOPES,
            }
            return httpx.Response(
                200,
                json={
                    "access_token": _TOKEN,
                    "token_type": "Bearer",
                    "expires_in": 300,
                    "scope": _SCOPES,
                },
            )

        assert request.headers["authorization"] == f"Bearer {_TOKEN}"
        if request.url.path.endswith("/overview"):
            return httpx.Response(
                200,
                json={
                    "source": "oxcart",
                    "tenant_id": "4d9be24d-19ad-4f4a-8d6b-0a9f55391c74",
                    "organisation_id": "c7e868d5-10ed-4f8a-a640-2ae0c596f729",
                    "generated_at": "2026-12-13T08:00:00Z",
                    "projects_total": 3,
                    "projects_by_status": {"active": 2, "completed": 1},
                    "work_items_total": 8,
                    "work_items_by_status": {"open": 5, "done": 3},
                    "work_items_by_priority": {"high": 2, "normal": 6},
                },
            )
        if request.url.path.endswith("/projects"):
            assert request.url.params["limit"] == "50"
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "e2b07046-1679-48e3-9c2d-dc6a44f61d3c",
                        "name": "PENTAGON integration",
                        "status": "active",
                        "priority": "high",
                        "created_at": "2026-12-10T08:00:00Z",
                        "updated_at": "2026-12-13T08:00:00Z",
                    }
                ],
            )
        if request.url.path.endswith("/work-items"):
            assert request.url.params["limit"] == "50"
            return httpx.Response(
                200,
                json=[
                    {
                        "id": "66b9db09-504c-4d2e-8105-733f8f4ab9f7",
                        "title": "Implement read-only connector",
                        "work_type": "integration",
                        "status": "in_progress",
                        "priority": "high",
                        "project_id": "e2b07046-1679-48e3-9c2d-dc6a44f61d3c",
                        "created_at": "2026-12-12T08:00:00Z",
                    }
                ],
            )
        pytest.fail(f"Unexpected OXCART endpoint: {request.url.path}")

    client = OxcartReadOnlyClient(config, transport=httpx.MockTransport(handler))
    evidence = await client.read_evidence()

    assert evidence.source == "oxcart"
    assert evidence.overview.projects_total == 3
    assert len(evidence.projects) == 1
    assert len(evidence.work_items) == 1
    assert evidence.projects[0].name == "PENTAGON integration"
    assert evidence.work_items[0].title == "Implement read-only connector"
    assert isinstance(evidence.retrieved_at, datetime)
    assert evidence.overview.model_fields_set
    assert seen == [
        ("POST", "/api/v1/auth/service-token", None),
        ("GET", "/api/v1/integrations/pentagon/v1/overview", f"Bearer {_TOKEN}"),
        ("GET", "/api/v1/integrations/pentagon/v1/projects", f"Bearer {_TOKEN}"),
        ("GET", "/api/v1/integrations/pentagon/v1/work-items", f"Bearer {_TOKEN}"),
    ]


@pytest.mark.asyncio
async def test_insufficient_service_scopes_fail_closed_before_resource_reads(
    config: OxcartClientConfig,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/service-token"):
            return httpx.Response(
                200,
                json={
                    "access_token": _TOKEN,
                    "token_type": "Bearer",
                    "expires_in": 300,
                    "scope": ["oxcart.executive_overview.read"],
                },
            )
        pytest.fail("Resource reads must not be attempted with incomplete scopes.")

    client = OxcartReadOnlyClient(config, transport=httpx.MockTransport(handler))
    with pytest.raises(OxcartScopeNotGranted):
        await client.read_evidence()


@pytest.mark.asyncio
async def test_upstream_errors_are_not_exposed_to_pentagon_callers(
    config: OxcartClientConfig,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(403, json={"detail": "internal tenant lookup information"})

    client = OxcartReadOnlyClient(config, transport=httpx.MockTransport(handler))
    with pytest.raises(OxcartScopeNotGranted):
        await client.read_evidence()


@pytest.mark.asyncio
async def test_invalid_resource_payload_fails_closed(config: OxcartClientConfig) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/service-token"):
            return httpx.Response(
                200,
                json={"access_token": _TOKEN, "token_type": "Bearer", "expires_in": 300, "scope": _SCOPES},
            )
        if request.url.path.endswith("/overview"):
            return httpx.Response(
                200,
                json={
                    "source": "oxcart",
                    "generated_at": "2026-12-13T08:00:00Z",
                    "projects_total": -1,
                    "projects_by_status": {},
                    "work_items_total": 0,
                    "work_items_by_status": {},
                    "work_items_by_priority": {},
                },
            )
        if request.url.path.endswith("/projects"):
            return httpx.Response(200, json=[])
        return httpx.Response(200, json=[])

    client = OxcartReadOnlyClient(config, transport=httpx.MockTransport(handler))
    with pytest.raises(OxcartUpstreamUnavailable):
        await client.read_evidence()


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
    with pytest.raises(HTTPException) as exc:
        _require_oxcart_workspace(other_workspace)
    assert exc.value.status_code == 404
