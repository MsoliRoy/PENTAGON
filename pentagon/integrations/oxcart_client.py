"""PENTAGON's bounded, read-only client for the OXCART service API.

Each evidence request uses one short-lived token carrying exactly the three
read scopes required by this bundle. The token is cached only for the lifetime
of this request-scoped client, is never persisted or logged, and grants no
write capability.
"""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime
from json import JSONDecodeError
from typing import Literal
from urllib.parse import urlsplit
from uuid import UUID

import httpx
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from pentagon.integrations.oxcart_schemas import (
    OxcartEvidenceRead,
    OxcartOverviewRead,
    OxcartProjectRead,
    OxcartWorkItemRead,
)

OxcartScope = Literal[
    "oxcart.executive_overview.read",
    "oxcart.projects.read",
    "oxcart.work_items.read",
]
_EVIDENCE_SCOPES: tuple[OxcartScope, ...] = (
    "oxcart.executive_overview.read",
    "oxcart.projects.read",
    "oxcart.work_items.read",
)
_TOKEN_RESPONSE_LIMIT = 65_536
_RESOURCE_RESPONSE_LIMIT = 1_048_576


class OxcartIntegrationError(Exception):
    """Base class for deliberately sanitised OXCART integration failures."""


class OxcartScopeNotGranted(OxcartIntegrationError):
    """The OXCART service identity lacks the exact evidence-read grant."""


class OxcartAuthenticationFailed(OxcartIntegrationError):
    """OXCART rejected the service credentials or refreshed bearer token."""


class OxcartUpstreamUnavailable(OxcartIntegrationError):
    """OXCART did not return a bounded, valid response."""


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class _TokenResponse(_StrictModel):
    access_token: str = Field(min_length=20, max_length=256)
    token_type: Literal["Bearer"]
    expires_in: int = Field(gt=15, le=300)
    scope: list[OxcartScope] = Field(min_length=1, max_length=3)


@dataclass(frozen=True, slots=True)
class OxcartClientConfig:
    base_url: str
    client_id: str
    client_secret: str = field(repr=False, compare=False)
    timeout_seconds: float = 10.0
    expected_tenant_id: UUID | None = None
    expected_organisation_id: UUID | None = None


class OxcartReadOnlyClient:
    """Request-scoped OXCART adapter with an exact, read-only scope bundle."""

    def __init__(
        self,
        config: OxcartClientConfig,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        try:
            parsed = urlsplit(config.base_url)
            port = parsed.port
        except ValueError:
            raise ValueError("OXCART base URL must be a fixed HTTP(S) origin.") from None
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
            or (port is not None and not 1 <= port <= 65535)
        ):
            raise ValueError("OXCART base URL must be a fixed HTTP(S) origin.")
        if not config.client_id or not config.client_secret:
            raise ValueError("OXCART service credentials are required.")
        if not 2 <= config.timeout_seconds <= 30:
            raise ValueError("OXCART timeout must be between 2 and 30 seconds.")

        self._client_id = config.client_id
        self._client_secret = config.client_secret
        self._expected_tenant_id = config.expected_tenant_id
        self._expected_organisation_id = config.expected_organisation_id
        self._http = httpx.AsyncClient(
            base_url=config.base_url.rstrip("/") + "/",
            timeout=httpx.Timeout(config.timeout_seconds),
            limits=httpx.Limits(max_connections=5, max_keepalive_connections=2),
            transport=transport,
            follow_redirects=False,
            trust_env=False,
            headers={"Accept": "application/json"},
        )
        self._token: tuple[str, float] | None = None
        self._token_lock = asyncio.Lock()
        self._closed = False

    async def __aenter__(self) -> OxcartReadOnlyClient:
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        if not self._closed:
            self._closed = True
            await self._http.aclose()
            self._token = None

    @staticmethod
    def _classify_response(response: httpx.Response) -> None:
        if response.status_code == 401:
            raise OxcartAuthenticationFailed(
                "OXCART rejected the service credentials or access token."
            )
        if response.status_code == 403:
            raise OxcartScopeNotGranted(
                "The OXCART service identity is not authorised for this read."
            )
        if not 200 <= response.status_code < 300:
            raise OxcartUpstreamUnavailable(
                "OXCART did not return a successful response."
            )

    @staticmethod
    async def _bounded_json(response: httpx.Response, *, max_bytes: int) -> object:
        body = bytearray()
        async for chunk in response.aiter_bytes():
            if len(body) + len(chunk) > max_bytes:
                raise OxcartUpstreamUnavailable(
                    "OXCART response exceeds the permitted size."
                )
            body.extend(chunk)
        try:
            return json.loads(body)
        except (JSONDecodeError, UnicodeDecodeError, TypeError):
            raise OxcartUpstreamUnavailable(
                "OXCART returned an invalid JSON response."
            ) from None

    @staticmethod
    def _trace_headers(correlation_id: str | None) -> dict[str, str]:
        if not correlation_id:
            return {}
        return {"X-Correlation-ID": correlation_id[:100]}

    async def _send_token_request(
        self,
        *,
        trace_headers: dict[str, str],
    ) -> _TokenResponse:
        try:
            async with self._http.stream(
                "POST",
                "/api/v1/auth/service-token",
                headers={
                    "Content-Type": "application/json",
                    **trace_headers,
                },
                json={
                    "grant_type": "client_credentials",
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                    "scopes": list(_EVIDENCE_SCOPES),
                },
            ) as response:
                self._classify_response(response)
                payload = await self._bounded_json(
                    response,
                    max_bytes=_TOKEN_RESPONSE_LIMIT,
                )
        except OxcartIntegrationError:
            raise
        except httpx.TimeoutException:
            raise OxcartUpstreamUnavailable("OXCART token request timed out.") from None
        except httpx.RequestError:
            raise OxcartUpstreamUnavailable("OXCART token endpoint is unavailable.") from None

        try:
            token = _TokenResponse.model_validate(payload)
        except (ValidationError, ValueError, TypeError):
            raise OxcartUpstreamUnavailable(
                "OXCART returned an invalid service-token response."
            ) from None
        if (
            not token.access_token.startswith("oxcart_at_")
            or len(token.scope) != len(_EVIDENCE_SCOPES)
            or set(token.scope) != set(_EVIDENCE_SCOPES)
        ):
            raise OxcartScopeNotGranted(
                "OXCART did not return the exact approved evidence-read scopes."
            )
        return token

    async def _access_token(
        self,
        *,
        trace_headers: dict[str, str],
    ) -> str:
        cached = self._token
        if cached is not None and cached[1] > time.monotonic():
            return cached[0]

        async with self._token_lock:
            cached = self._token
            if cached is not None and cached[1] > time.monotonic():
                return cached[0]
            token = await self._send_token_request(trace_headers=trace_headers)
            self._token = (
                token.access_token,
                time.monotonic() + token.expires_in - 15,
            )
            return token.access_token

    async def _get_json(
        self,
        path: str,
        *,
        trace_headers: dict[str, str],
        params: dict[str, int] | None = None,
    ) -> object:
        if self._closed:
            raise OxcartUpstreamUnavailable("OXCART client is already closed.")

        for attempt in range(2):
            access_token = await self._access_token(
                trace_headers=trace_headers,
            )
            try:
                async with self._http.stream(
                    "GET",
                    path,
                    params=params,
                    headers={
                        "Authorization": f"Bearer {access_token}",
                        **trace_headers,
                    },
                ) as response:
                    if response.status_code == 401 and attempt == 0:
                        async with self._token_lock:
                            cached = self._token
                            if cached is not None and cached[0] == access_token:
                                self._token = None
                        continue
                    self._classify_response(response)
                    return await self._bounded_json(
                        response,
                        max_bytes=_RESOURCE_RESPONSE_LIMIT,
                    )
            except OxcartIntegrationError:
                raise
            except httpx.TimeoutException:
                raise OxcartUpstreamUnavailable("OXCART read request timed out.") from None
            except httpx.RequestError:
                raise OxcartUpstreamUnavailable("OXCART read endpoint is unavailable.") from None

        raise OxcartAuthenticationFailed(
            "OXCART rejected the refreshed service access token."
        )

    async def read_evidence(
        self,
        *,
        correlation_id: str | None = None,
    ) -> OxcartEvidenceRead:
        trace_headers = self._trace_headers(correlation_id)

        overview_payload = await self._get_json(
            "/api/v1/integrations/pentagon/v1/overview",
            trace_headers=trace_headers,
        )
        try:
            overview = OxcartOverviewRead.model_validate(overview_payload)
        except (ValidationError, ValueError, TypeError):
            raise OxcartUpstreamUnavailable(
                "OXCART executive overview does not match the agreed response contract."
            ) from None

        # Independent tenant boundary: never trust token issuance alone. Reject a
        # response whose tenant/organisation does not match the approved mapping.
        if self._expected_tenant_id is not None and overview.tenant_id != self._expected_tenant_id:
            raise OxcartUpstreamUnavailable(
                "OXCART executive overview tenant does not match the approved mapping."
            )
        if (
            self._expected_organisation_id is not None
            and overview.organisation_id != self._expected_organisation_id
        ):
            raise OxcartUpstreamUnavailable(
                "OXCART executive overview organisation does not match the approved mapping."
            )

        projects_payload = await self._get_json(
            "/api/v1/integrations/pentagon/v1/projects",
            trace_headers=trace_headers,
            params={"limit": 50},
        )
        if not isinstance(projects_payload, list):
            raise OxcartUpstreamUnavailable(
                "OXCART project data does not match the agreed response contract."
            )
        try:
            projects = [
                OxcartProjectRead.model_validate(item)
                for item in projects_payload
            ]
        except (ValidationError, ValueError, TypeError):
            raise OxcartUpstreamUnavailable(
                "OXCART project data does not match the agreed response contract."
            ) from None

        work_items_payload = await self._get_json(
            "/api/v1/integrations/pentagon/v1/work-items",
            trace_headers=trace_headers,
            params={"limit": 50},
        )
        if not isinstance(work_items_payload, list):
            raise OxcartUpstreamUnavailable(
                "OXCART work-item data does not match the agreed response contract."
            )
        try:
            work_items = [
                OxcartWorkItemRead.model_validate(item)
                for item in work_items_payload
            ]
        except (ValidationError, ValueError, TypeError):
            raise OxcartUpstreamUnavailable(
                "OXCART work-item data does not match the agreed response contract."
            ) from None

        return OxcartEvidenceRead(
            retrieved_at=datetime.now(UTC),
            overview=overview,
            projects=projects,
            work_items=work_items,
        )
