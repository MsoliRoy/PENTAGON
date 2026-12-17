"""Read-only GitHub App client for workspace-approved repositories.

Every access token is installation-scoped to one repository and one read-only
permission set. Tokens are memory-only and are never returned or persisted.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from json import JSONDecodeError
from typing import Any

import httpx
import jwt

_API_ROOT = "https://api.github.com"
_API_VERSION = "2022-11-28"
_TOKEN_RESPONSE_LIMIT = 65_536
_RESOURCE_RESPONSE_LIMIT = 1_048_576
_REPOSITORY_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9][A-Za-z0-9_.-]*$")


class GitHubIntegrationError(Exception):
    """Base class for safe, user-facing GitHub integration failures."""


class GitHubRepositoryNotAllowed(GitHubIntegrationError):
    """The requested repository is not in the server-side allowlist."""


class GitHubUpstreamUnavailable(GitHubIntegrationError):
    """GitHub could not be reached or returned an unusable response."""


@dataclass(frozen=True, slots=True)
class GitHubAppConfig:
    app_id: str
    installation_id: str
    private_key: str = field(repr=False, compare=False)
    allowed_repositories: frozenset[str]
    timeout_seconds: float = 10.0


class GitHubAppClient:
    def __init__(
        self,
        config: GitHubAppConfig,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self.config = config
        self._transport = transport

    @staticmethod
    def _normalise_repository(repository: str) -> str:
        value = repository.strip()
        if not _REPOSITORY_PATTERN.fullmatch(value):
            raise GitHubRepositoryNotAllowed
        return value

    def _require_allowed_repository(self, repository: str) -> str:
        value = self._normalise_repository(repository)
        allowed = {item.casefold() for item in self.config.allowed_repositories}
        if value.casefold() not in allowed:
            raise GitHubRepositoryNotAllowed
        return value

    def _app_jwt(self) -> str:
        now = int(datetime.now(UTC).timestamp())
        claims = {
            "iat": now - 60,
            "exp": now + 8 * 60,
            "iss": self.config.app_id,
        }
        try:
            return jwt.encode(claims, self.config.private_key, algorithm="RS256")
        except Exception:
            raise GitHubUpstreamUnavailable from None

    async def _installation_token(
        self,
        client: httpx.AsyncClient,
        repository: str,
        permission: str,
    ) -> str:
        repository_name = repository.split("/", maxsplit=1)[1]
        async with client.stream(
            "POST",
            f"{_API_ROOT}/app/installations/{self.config.installation_id}/access_tokens",
            headers={
                "Accept": "application/vnd.github+json",
                "Authorization": f"Bearer {self._app_jwt()}",
                "X-GitHub-Api-Version": _API_VERSION,
            },
            json={
                "repositories": [repository_name],
                "permissions": {permission: "read"},
            },
        ) as response:
            payload = await self._json_response(
                response,
                expected_status=201,
                max_bytes=_TOKEN_RESPONSE_LIMIT,
            )
        token = payload.get("token") if isinstance(payload, dict) else None
        permissions = payload.get("permissions") if isinstance(payload, dict) else None
        if (
            not isinstance(token, str)
            or not token
            or not isinstance(permissions, dict)
            or permissions.get(permission) != "read"
            or any(value != "read" for value in permissions.values())
            or set(permissions) - {"metadata", permission}
        ):
            raise GitHubUpstreamUnavailable
        return token

    @staticmethod
    async def _json_response(
        response: httpx.Response,
        *,
        expected_status: int,
        max_bytes: int,
    ) -> Any:
        if response.status_code != expected_status:
            raise GitHubUpstreamUnavailable
        body = bytearray()
        async for chunk in response.aiter_bytes():
            if len(body) + len(chunk) > max_bytes:
                raise GitHubUpstreamUnavailable
            body.extend(chunk)
        try:
            return json.loads(body)
        except (JSONDecodeError, UnicodeDecodeError, TypeError):
            raise GitHubUpstreamUnavailable from None

    async def _get(
        self,
        repository: str,
        *,
        permission: str,
        path: str,
        params: dict[str, str | int] | None = None,
    ) -> Any:
        canonical = self._require_allowed_repository(repository)
        owner, name = canonical.split("/", maxsplit=1)
        try:
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(self.config.timeout_seconds),
                transport=self._transport,
                trust_env=False,
                follow_redirects=False,
            ) as client:
                token = await self._installation_token(client, canonical, permission)
                async with client.stream(
                    "GET",
                    f"{_API_ROOT}/repos/{owner}/{name}/{path}",
                    headers={
                        "Accept": "application/vnd.github+json",
                        "Authorization": f"Bearer {token}",
                        "X-GitHub-Api-Version": _API_VERSION,
                    },
                    params=params,
                ) as response:
                    return await self._json_response(
                        response,
                        expected_status=200,
                        max_bytes=_RESOURCE_RESPONSE_LIMIT,
                    )
        except GitHubIntegrationError:
            raise
        except httpx.HTTPError:
            raise GitHubUpstreamUnavailable from None

    async def list_pull_requests(
        self,
        repository: str,
        *,
        state: str = "open",
        per_page: int = 25,
    ) -> list[dict[str, Any]]:
        if state not in {"open", "closed", "all"} or not 1 <= per_page <= 50:
            raise ValueError("Invalid GitHub pull-request query.")
        payload = await self._get(
            repository,
            permission="pull_requests",
            path="pulls",
            params={"state": state, "per_page": per_page, "sort": "updated", "direction": "desc"},
        )
        if not isinstance(payload, list):
            raise GitHubUpstreamUnavailable

        items: list[dict[str, Any]] = []
        for item in payload:
            if not isinstance(item, dict):
                raise GitHubUpstreamUnavailable
            head = item.get("head")
            base = item.get("base")
            if not isinstance(head, dict) or not isinstance(base, dict):
                raise GitHubUpstreamUnavailable
            try:
                number = int(item["number"])
                title = str(item["title"])[:512]
                pr_state = str(item["state"])
                created_at = str(item["created_at"])
                updated_at = str(item["updated_at"])
                head_branch = str(head["ref"])[:255]
                base_branch = str(base["ref"])[:255]
            except (KeyError, TypeError, ValueError):
                raise GitHubUpstreamUnavailable from None
            if number < 1 or pr_state not in {"open", "closed"}:
                raise GitHubUpstreamUnavailable
            items.append(
                {
                    "number": number,
                    "title": title,
                    "state": pr_state,
                    "draft": bool(item.get("draft", False)),
                    "merged": item.get("merged_at") is not None,
                    "head_branch": head_branch,
                    "base_branch": base_branch,
                    "created_at": created_at,
                    "updated_at": updated_at,
                    "url": f"https://github.com/{repository}/pull/{number}",
                }
            )
        return items

    async def list_workflow_runs(
        self,
        repository: str,
        *,
        per_page: int = 25,
    ) -> list[dict[str, Any]]:
        if not 1 <= per_page <= 50:
            raise ValueError("Invalid GitHub workflow query.")
        payload = await self._get(
            repository,
            permission="actions",
            path="actions/runs",
            params={"per_page": per_page, "page": 1},
        )
        runs = payload.get("workflow_runs") if isinstance(payload, dict) else None
        if not isinstance(runs, list):
            raise GitHubUpstreamUnavailable

        items: list[dict[str, Any]] = []
        for item in runs:
            if not isinstance(item, dict):
                raise GitHubUpstreamUnavailable
            try:
                run_id = int(item["id"])
                items.append(
                    {
                        "id": run_id,
                        "name": str(item.get("name") or "Workflow")[:200],
                        "event": str(item.get("event") or "unknown")[:80],
                        "status": str(item.get("status") or "unknown")[:80],
                        "conclusion": (
                            str(item["conclusion"])[:80]
                            if item.get("conclusion") is not None
                            else None
                        ),
                        "branch": str(item.get("head_branch") or "")[:255],
                        "created_at": str(item["created_at"]),
                        "updated_at": str(item["updated_at"]),
                        "url": f"https://github.com/{repository}/actions/runs/{run_id}",
                    }
                )
            except (KeyError, TypeError, ValueError):
                raise GitHubUpstreamUnavailable from None
            if run_id < 1:
                raise GitHubUpstreamUnavailable
        return items
