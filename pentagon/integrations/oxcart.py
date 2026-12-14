from __future__ import annotations

import asyncio
import time
from datetime import datetime
from typing import Literal
from uuid import UUID

import httpx
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from pentagon.core.config import Settings, settings

OxcartScope = Literal[
    "oxcart.executive_overview.read",
    "oxcart.projects.read",
    "oxcart.work_items.read",
]


class OxcartIntegrationError(RuntimeError):
    """Base class for deliberately sanitised connector errors."""


class OxcartNotConfiguredError(OxcartIntegrationError):
    """Raised when the optional connector has not been configured."""


class OxcartAuthenticationError(OxcartIntegrationError):
    """Raised when OXCART rejects the configured service identity."""


class OxcartPermissionError(OxcartIntegrationError):
    """Raised when the service identity lacks the requested read scope."""


class OxcartUnavailableError(OxcartIntegrationError):
    """Raised when the OXCART API cannot be reached or returns a server error."""


class OxcartProtocolError(OxcartIntegrationError):
    """Raised when OXCART returns a response outside the pinned contract."""


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class _TokenResponse(_StrictModel):
    access_token: str = Field(min_length=20, max_length=256)
    token_type: Literal["Bearer"]
    expires_in: int = Field(gt=15, le=300)
    scope: list[OxcartScope] = Field(min_length=1, max_length=3)


class OxcartExecutiveOverview(_StrictModel):
    source: Literal["oxcart"]
    tenant_id: UUID
    organisation_id: UUID
    generated_at: datetime
    projects_total: int = Field(ge=0)
    projects_by_status: dict[str, int]
    work_items_total: int = Field(ge=0)
    work_items_by_status: dict[str, int]
    work_items_by_priority: dict[str, int]


class OxcartProject(_StrictModel):
    id: UUID
    name: str = Field(min_length=1, max_length=200)
    status: str = Field(min_length=1, max_length=48)
    priority: str = Field(min_length=1, max_length=48)
    created_at: datetime
    updated_at: datetime


class OxcartWorkItem(_StrictModel):
    id: UUID
    title: str = Field(min_length=1, max_length=240)
    work_type: str = Field(min_length=1, max_length=64)
    status: str = Field(min_length=1, max_length=48)
    priority: str = Field(min_length=1, max_length=48)
    project_id: UUID | None
    created_at: datetime


_PROJECTS_ADAPTER = TypeAdapter(list[OxcartProject])
_WORK_ITEMS_ADAPTER = TypeAdapter(list[OxcartWorkItem])


class OxcartClient:
    """Narrow, server-only OXCART read adapter.

    The client requests one narrowly scoped, five-minute token per resource
    scope. Tokens are cached in memory only and are never persisted or logged.
    """

    def __init__(
        self,
        configuration: Settings = settings,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        if (
            not configuration.oxcart_base_url
            or not configuration.oxcart_client_id
            or not configuration.oxcart_client_secret
        ):
            raise OxcartNotConfiguredError("OXCART connector is not configured.")

        self._client_id = configuration.oxcart_client_id
        self._client_secret = configuration.oxcart_client_secret.get_secret_value()
        self._base_url = configuration.oxcart_base_url.rstrip("/") + "/"
        self._http = httpx.AsyncClient(
            base_url=self._base_url,
            transport=transport,
            timeout=httpx.Timeout(8.0, connect=3.0),
            limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
            follow_redirects=False,
            trust_env=False,
            headers={"Accept": "application/json"},
        )
        self._tokens: dict[str, tuple[str, float]] = {}
        self._token_lock = asyncio.Lock()

    async def __aenter__(self) -> "OxcartClient":
        return self

    async def __aexit__(self, *_: object) -> None:
        await self.aclose()

    async def aclose(self) -> None:
        await self._http.aclose()

    @staticmethod
    def _classify_response(response: httpx.Response, *, operation: str) -> None:
        if response.status_code == 401:
            raise OxcartAuthenticationError(
                "OXCART rejected the service credentials or access token."
            )
        if response.status_code == 403:
            raise OxcartPermissionError(
                "The OXCART service identity is not authorised for this read scope."
            )
        if not 200 <= response.status_code < 300:
            raise OxcartUnavailableError(
                f"OXCART {operation} failed with HTTP {response.status_code}."
            )

    async def _send_token_request(self, scope: OxcartScope) -> _TokenResponse:
        try:
            response = await self._http.post(
                "auth/service-token",
                json={
                    "grant_type": "client_credentials",
                    "client_id": self._client_id,
                    "client_secret": self._client_secret,
                    "scopes": [scope],
                },
            )
        except httpx.TimeoutException:
            raise OxcartUnavailableError("OXCART token request timed out.") from None
        except httpx.RequestError:
            raise OxcartUnavailableError("OXCART token endpoint is unavailable.") from None

        self._classify_response(response, operation="token request")
        if len(response.content) > 65536:
            raise OxcartProtocolError("OXCART token response exceeds the permitted size.")
        try:
            token = _TokenResponse.model_validate(response.json())
        except (ValueError, ValidationError):
            raise OxcartProtocolError("OXCART returned an invalid token response.") from None

        returned_scopes = set(token.scope)
        if returned_scopes != {scope} or not token.access_token.startswith("oxcart_at_"):
            raise OxcartProtocolError(
                "OXCART returned a token that does not match the requested scope."
            )
        return token

    async def _access_token(self, scope: OxcartScope) -> str:
        cached = self._tokens.get(scope)
        if cached is not None and cached[1] > time.monotonic():
            return cached[0]

        async with self._token_lock:
            cached = self._tokens.get(scope)
            if cached is not None and cached[1] > time.monotonic():
                return cached[0]
            token = await self._send_token_request(scope)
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
        params: dict[str, int] | None = None,
    ) -> object:
        for attempt in range(2):
            token = await self._access_token(scope)
            try:
                response = await self._http.get(
                    path,
                    params=params,
                    headers={"Authorization": f"Bearer {token}"},
                )
            except httpx.TimeoutException:
                raise OxcartUnavailableError("OXCART read request timed out.") from None
            except httpx.RequestError:
                raise OxcartUnavailableError("OXCART read endpoint is unavailable.") from None

            if response.status_code == 401 and attempt == 0:
                async with self._token_lock:
                    self._tokens.pop(scope, None)
                continue
            self._classify_response(response, operation="read request")
            if len(response.content) > 1_048_576:
                raise OxcartProtocolError("OXCART read response exceeds the 1 MiB limit.")
            try:
                return response.json()
            except ValueError:
                raise OxcartProtocolError("OXCART returned a non-JSON response.") from None

        raise OxcartAuthenticationError("OXCART rejected the refreshed access token.")

    async def executive_overview(self) -> OxcartExecutiveOverview:
        payload = await self._get_json(
            "integrations/pentagon/v1/overview",
            scope="oxcart.executive_overview.read",
        )
        try:
            return OxcartExecutiveOverview.model_validate(payload)
        except ValidationError:
            raise OxcartProtocolError(
                "OXCART executive overview does not match the agreed response contract."
            ) from None

    async def projects(self, *, limit: int = 50) -> list[OxcartProject]:
        if not 1 <= limit <= 100:
            raise ValueError("OXCART project limit must be between 1 and 100.")
        payload = await self._get_json(
            "integrations/pentagon/v1/projects",
            scope="oxcart.projects.read",
            params={"limit": limit},
        )
        try:
            return _PROJECTS_ADAPTER.validate_python(payload)
        except ValidationError:
            raise OxcartProtocolError(
                "OXCART project data does not match the agreed response contract."
            ) from None

    async def work_items(self, *, limit: int = 50) -> list[OxcartWorkItem]:
        if not 1 <= limit <= 100:
            raise ValueError("OXCART work-item limit must be between 1 and 100.")
        payload = await self._get_json(
            "integrations/pentagon/v1/work-items",
            scope="oxcart.work_items.read",
            params={"limit": limit},
        )
        try:
            return _WORK_ITEMS_ADAPTER.validate_python(payload)
        except ValidationError:
            raise OxcartProtocolError(
                "OXCART work-item data does not match the agreed response contract."
            ) from None
