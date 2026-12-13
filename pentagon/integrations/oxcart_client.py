"""PENTAGON's bounded read-only client for the OXCART service API.

The service client secret is used only for the token exchange and is never
returned, persisted, or logged by this adapter. Resource calls use a five-minute
opaque access token and fixed API paths on a configured server-side origin.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlsplit

import httpx

from pentagon.integrations.oxcart_schemas import (
    OxcartEvidenceRead,
    OxcartOverviewRead,
    OxcartProjectRead,
    OxcartWorkItemRead,
)

_REQUIRED_SCOPES = (
    "oxcart.executive_overview.read",
    "oxcart.projects.read",
    "oxcart.work_items.read",
)


class OxcartIntegrationError(Exception):
    """Base class for safe, user-facing OXCART integration failures."""


class OxcartScopeNotGranted(OxcartIntegrationError):
    """The OXCART service client does not have the complete read-only grant."""


class OxcartUpstreamUnavailable(OxcartIntegrationError):
    """OXCART did not return a valid response within the bounded request."""


@dataclass(frozen=True, slots=True)
class OxcartClientConfig:
    base_url: str
    client_id: str
    client_secret: str = field(repr=False, compare=False)
    timeout_seconds: float = 10.0


class OxcartReadOnlyClient:
    def __init__(
        self,
        config: OxcartClientConfig,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        parsed = urlsplit(config.base_url)
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("OXCART base URL must be a fixed HTTP(S) origin.")
        if not config.client_id or not config.client_secret:
            raise ValueError("OXCART service credentials are required.")
        if not 2 <= config.timeout_seconds <= 30:
            raise ValueError("OXCART timeout must be between 2 and 30 seconds.")
        self.config = config
        self._base_url = config.base_url.rstrip("/")
        self._transport = transport

    @staticmethod
    def _json_response(response: httpx.Response, *, expected_status: int = 200) -> Any:
        if response.status_code == 403:
            raise OxcartScopeNotGranted
        if response.status_code != expected_status:
            raise OxcartUpstreamUnavailable
        try:
            return response.json()
        except ValueError:
            raise OxcartUpstreamUnavailable from None

    async def read_evidence(
        self,
        *,
        correlation_id: str | None = None,
    ) -> OxcartEvidenceRead:
        timeout = httpx.Timeout(self.config.timeout_seconds)
        trace_headers = (
            {"X-Correlation-ID": correlation_id[:100]}
            if correlation_id
            else {}
        )
        try:
            async with httpx.AsyncClient(
                base_url=self._base_url,
                timeout=timeout,
                transport=self._transport,
                trust_env=False,
                follow_redirects=False,
            ) as client:
                token_response = await client.post(
                    "/api/v1/auth/service-token",
                    headers={
                        "Accept": "application/json",
                        "Content-Type": "application/json",
                        **trace_headers,
                    },
                    json={
                        "grant_type": "client_credentials",
                        "client_id": self.config.client_id,
                        "client_secret": self.config.client_secret,
                        "scopes": list(_REQUIRED_SCOPES),
                    },
                )
                token_payload = self._json_response(token_response)
                if not isinstance(token_payload, dict):
                    raise OxcartUpstreamUnavailable
                access_token = token_payload.get("access_token")
                expires_in = token_payload.get("expires_in")
                token_type = token_payload.get("token_type")
                scopes = token_payload.get("scope")
                if (
                    not isinstance(access_token, str)
                    or not access_token.startswith("oxcart_at_")
                    or token_type != "Bearer"
                    or type(expires_in) is not int
                    or not 1 <= expires_in <= 300
                    or not isinstance(scopes, list)
                    or not set(_REQUIRED_SCOPES).issubset(
                        {scope for scope in scopes if isinstance(scope, str)}
                    )
                ):
                    raise OxcartScopeNotGranted

                headers = {
                    "Accept": "application/json",
                    "Authorization": f"Bearer {access_token}",
                    **trace_headers,
                }
                overview_response = await client.get(
                    "/api/v1/integrations/pentagon/v1/overview",
                    headers=headers,
                )
                projects_response = await client.get(
                    "/api/v1/integrations/pentagon/v1/projects",
                    headers=headers,
                    params={"limit": 50},
                )
                work_items_response = await client.get(
                    "/api/v1/integrations/pentagon/v1/work-items",
                    headers=headers,
                    params={"limit": 50},
                )
                overview_payload = self._json_response(overview_response)
                projects_payload = self._json_response(projects_response)
                work_items_payload = self._json_response(work_items_response)

        except OxcartIntegrationError:
            raise
        except (httpx.HTTPError, ValueError, TypeError):
            raise OxcartUpstreamUnavailable from None

        if not isinstance(projects_payload, list) or not isinstance(work_items_payload, list):
            raise OxcartUpstreamUnavailable

        try:
            overview = OxcartOverviewRead.model_validate(overview_payload)
            projects = [
                OxcartProjectRead.model_validate(item) for item in projects_payload
            ]
            work_items = [
                OxcartWorkItemRead.model_validate(item) for item in work_items_payload
            ]
            return OxcartEvidenceRead(
                retrieved_at=datetime.now(UTC),
                overview=overview,
                projects=projects,
                work_items=work_items,
            )
        except (ValueError, TypeError):
            raise OxcartUpstreamUnavailable from None
