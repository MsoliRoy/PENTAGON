"""PENTAGON's scoped, read-only client for the OXCART service API.

Each resource read uses a separate, exact-scope five-minute token. Tokens are
cached only for the lifetime of this request-scoped client and are never
persisted or logged. The client exposes no write methods.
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

_OVERVIEW_SCOPE: OxcartScope = "oxcart.executive_overview.read"
_PROJECTS_SCOPE: OxcartScope = "oxcart.projects.read"
_WORK_ITEMS_SCOPE: OxcartScope = "oxcart.work_items.read"
_TOKEN_RESPONSE_LIMIT = 65_536
_RESOURCE_RESPONSE_LIMIT = 1_048_576


class OxcartIntegrationError(Exception):
    """Base class for deliberately sanitised OXCART integration failures."""


class OxcartScopeNotGranted(OxcartIntegrationError):
    """The OXCART service identity lacks the exact scope needed for a read."""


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
    scope: list[OxcartScope] = Field(min_length=1, max_length=1)


@dataclass(frozen=True, slots=True)
class OxcartClientConfig:
    base_url: str
    client_id: str
    client_secret: str = field(repr=False, compare=False)
    timeout_seconds: float = 10.0


class OxcartReadOnlyClient:
    """Request-scoped OXCART adapter with exact-scope token attenuation."""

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
        self._base_url = config.base_url.rstrip("/") + "/"
        self._http = httpx.AsyncClient(
            base_url=self._base_url,
            timeout=httpx.Timeout(config.timeout_seconds),
            limits=httpx.Limits(max_connections=5, max_keepalive_connections=2),
            transport=transport,
            follow_redirects=False,
            trust_env=False,
            headers={"Accept": "application/json"},
        )
        self._tokens: dict[OxcartScope, tuple[str, float]] = {}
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
            self._tokens.clear()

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

    def _trace_headers(self, correlation_id: str | None) -> dict[str, str]:
        if not correlation_id:
            return {}
        return {"X-Correlation-ID": correlation_id[:100]}

    async def _send_token_request(
        self,
        scope: OxcartScope,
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
                    "scopes": [scope],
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
            or token.scope != [scope]
        ):
            raise OxcartScopeNotGranted(
                "OXCART did not return the exact requested read scope."
            )
        return token

    async def _access_token(
        self,
        scope: OxcartScope,
        *,
        trace_headers: dict[str, str],
    ) -> str:
        cached = self._tokens.get(scope)
        if cached is not None and cached[1] > time.monotonic():
            return cached[0]

        async with self._token_lock:
            cached = self._tokens.get(scope)
            if cached is not None and cached[1] > time.monotonic():
                return cached[0]
            token = await self._send_token_request(
                scope,
                trace_headers=trace_headers,
            )
            self._tokens[scope] = (
                token.access_token,
                time.monotonic() + token.expires_in - 15,
            )
            return token.access_token

    async def _get_json(
        self,
        path: str,
        *,
        scope: OxcartScope,
        trace_headers: dict[str, str],
        params: dict[str, int] | None = None,
    ) -> object:
        if self._closed:
            raise OxcartUpstreamUnavailable("OXCART client is already closed.")

        for attempt in range(2):
            access_token = await self._access_token(
                scope,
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
                            cached = self._tokens.get(scope)
                            if cached is not None and cached[0] == access_token:
                                self._tokens.pop(scope, None)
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
            scope=_OVERVIEW_SCOPE,
            trace_headers=trace_headers,
        )
        projects_payload = await self._get_json(
            "/api/v1/integrations/pentagon/v1/projects",
            scope=_PROJECTS_SCOPE,
            trace_headers=trace_headers,
            params={"limit": 50},
        )
        work_items_payload = await self._get_json(
            "/api/v1/integrations/pentagon/v1/work-items",
            scope=_WORK_ITEMS_SCOPE,
            trace_headers=trace_headers,
            params={"limit": 50},
        )

        if not isinstance(projects_payload, list) or not isinstance(
            work_items_payload, list
        ):
            raise OxcartUpstreamUnavailable(
                "OXCART returned evidence outside the agreed response contract."
            )

        try:
            overview = OxcartOverviewRead.model_validate(overview_payload)
            projects = [
                OxcartProjectRead.model_validate(item)
                for item in projects_payload
            ]
            work_items = [
                OxcartWorkItemRead.model_validate(item)
                for item in work_items_payload
            ]
            return OxcartEvidenceRead(
                retrieved_at=datetime.now(UTC),
                overview=overview,
                projects=projects,
                work_items=work_items,
            )
        except (ValidationError, ValueError, TypeError):
            raise OxcartUpstreamUnavailable(
                "OXCART evidence does not match the agreed response contract."
            ) from None
