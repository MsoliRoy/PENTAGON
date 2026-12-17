from __future__ import annotations

import json
from typing import Any

import httpx
import pytest

from pentagon.integrations.github_client import (
    GitHubAppClient,
    GitHubAppConfig,
    GitHubRepositoryNotAllowed,
    GitHubUpstreamUnavailable,
)


@pytest.fixture
def github_config() -> GitHubAppConfig:
    return GitHubAppConfig(
        app_id="12345",
        installation_id="67890",
        private_key="test-private-key",
        allowed_repositories=frozenset({"MsoliRoy/PENTAGON"}),
        timeout_seconds=5,
    )


@pytest.mark.asyncio
async def test_pull_request_read_mints_single_repo_read_only_token(
    github_config: GitHubAppConfig,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    encoded_claims: dict[str, Any] = {}

    def fake_encode(claims: dict[str, Any], key: str, algorithm: str) -> str:
        encoded_claims.update(claims)
        assert key == "test-private-key"
        assert algorithm == "RS256"
        return "signed-app-jwt"

    monkeypatch.setattr("pentagon.integrations.github_client.jwt.encode", fake_encode)

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            assert request.url.path == "/app/installations/67890/access_tokens"
            assert request.headers["authorization"] == "Bearer signed-app-jwt"
            assert json.loads(request.content) == {
                "repositories": ["PENTAGON"],
                "permissions": {"pull_requests": "read"},
            }
            return httpx.Response(201, json={"token": "short-lived-installation-token", "permissions": {"metadata": "read", "pull_requests": "read"}})

        assert request.method == "GET"
        assert request.url.path == "/repos/MsoliRoy/PENTAGON/pulls"
        assert request.headers["authorization"] == "Bearer short-lived-installation-token"
        assert request.url.params["state"] == "open"
        return httpx.Response(
            200,
            json=[
                {
                    "number": 17,
                    "title": "Read-only integration",
                    "state": "open",
                    "draft": True,
                    "merged_at": None,
                    "created_at": "2026-12-13T08:00:00Z",
                    "updated_at": "2026-12-13T08:30:00Z",
                    "head": {"ref": "integration/github-app-readonly"},
                    "base": {"ref": "architecture/roy-ai-ecosystem-blueprint"},
                    "body": "This body must not be returned.",
                    "user": {"login": "not-needed"},
                }
            ],
        )

    client = GitHubAppClient(github_config, transport=httpx.MockTransport(handler))
    items = await client.list_pull_requests("MsoliRoy/PENTAGON")

    assert encoded_claims["iss"] == "12345"
    assert encoded_claims["exp"] > encoded_claims["iat"]
    assert items == [
        {
            "number": 17,
            "title": "Read-only integration",
            "state": "open",
            "draft": True,
            "merged": False,
            "head_branch": "integration/github-app-readonly",
            "base_branch": "architecture/roy-ai-ecosystem-blueprint",
            "created_at": "2026-12-13T08:00:00Z",
            "updated_at": "2026-12-13T08:30:00Z",
            "url": "https://github.com/MsoliRoy/PENTAGON/pull/17",
        }
    ]
    assert "body" not in items[0]
    assert "user" not in items[0]


@pytest.mark.asyncio
async def test_workflow_run_token_requests_actions_read_only(
    github_config: GitHubAppConfig,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "pentagon.integrations.github_client.jwt.encode",
        lambda claims, key, algorithm: "signed-app-jwt",
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            assert json.loads(request.content) == {
                "repositories": ["PENTAGON"],
                "permissions": {"actions": "read"},
            }
            return httpx.Response(201, json={"token": "actions-read-token", "permissions": {"metadata": "read", "actions": "read"}})
        assert request.url.path == "/repos/MsoliRoy/PENTAGON/actions/runs"
        assert request.headers["authorization"] == "Bearer actions-read-token"
        return httpx.Response(
            200,
            json={
                "workflow_runs": [
                    {
                        "id": 901,
                        "name": "PENTAGON CI",
                        "event": "pull_request",
                        "status": "completed",
                        "conclusion": "success",
                        "head_branch": "integration/github-app-readonly",
                        "created_at": "2026-12-13T08:00:00Z",
                        "updated_at": "2026-12-13T08:45:00Z",
                    }
                ]
            },
        )

    client = GitHubAppClient(github_config, transport=httpx.MockTransport(handler))
    items = await client.list_workflow_runs("MsoliRoy/PENTAGON")

    assert items[0]["id"] == 901
    assert items[0]["conclusion"] == "success"
    assert items[0]["url"] == "https://github.com/MsoliRoy/PENTAGON/actions/runs/901"


@pytest.mark.asyncio
async def test_repository_outside_allowlist_is_rejected_before_network(
    github_config: GitHubAppConfig,
) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        pytest.fail("The client must reject the repository before making a network request.")

    client = GitHubAppClient(github_config, transport=httpx.MockTransport(handler))

    with pytest.raises(GitHubRepositoryNotAllowed):
        await client.list_pull_requests("MsoliRoy/another-repository")


@pytest.mark.asyncio
async def test_upstream_error_does_not_expose_github_response_body(
    github_config: GitHubAppConfig,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "pentagon.integrations.github_client.jwt.encode",
        lambda claims, key, algorithm: "signed-app-jwt",
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(201, json={"token": "short-lived-token", "permissions": {"metadata": "read", "pull_requests": "read"}})
        return httpx.Response(403, json={"message": "secret diagnostic from GitHub"})

    client = GitHubAppClient(github_config, transport=httpx.MockTransport(handler))

    with pytest.raises(GitHubUpstreamUnavailable):
        await client.list_pull_requests("MsoliRoy/PENTAGON")


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "repository",
    ["../PENTAGON", "owner/../PENTAGON", "owner/repository/extra", "owner/"],
)
async def test_ambiguous_repository_paths_are_rejected(
    github_config: GitHubAppConfig,
    repository: str,
) -> None:
    client = GitHubAppClient(github_config)
    with pytest.raises(GitHubRepositoryNotAllowed):
        await client.list_pull_requests(repository)


@pytest.mark.asyncio
async def test_installation_token_with_write_permission_is_rejected(
    github_config: GitHubAppConfig,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "pentagon.integrations.github_client.jwt.encode",
        lambda claims, key, algorithm: "signed-app-jwt",
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            201,
            json={
                "token": "unexpected-token",
                "permissions": {
                    "metadata": "read",
                    "pull_requests": "write",
                },
            },
        )

    client = GitHubAppClient(github_config, transport=httpx.MockTransport(handler))
    with pytest.raises(GitHubUpstreamUnavailable):
        await client.list_pull_requests("MsoliRoy/PENTAGON")


@pytest.mark.asyncio
async def test_oversized_github_response_is_rejected(
    github_config: GitHubAppConfig,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        "pentagon.integrations.github_client.jwt.encode",
        lambda claims, key, algorithm: "signed-app-jwt",
    )

    def handler(request: httpx.Request) -> httpx.Response:
        if request.method == "POST":
            return httpx.Response(
                201,
                json={
                    "token": "short-lived-token",
                    "permissions": {"metadata": "read", "pull_requests": "read"},
                },
            )
        return httpx.Response(200, content=b" " * 1_048_577)

    client = GitHubAppClient(github_config, transport=httpx.MockTransport(handler))
    with pytest.raises(GitHubUpstreamUnavailable):
        await client.list_pull_requests("MsoliRoy/PENTAGON")


def test_github_app_private_key_is_not_in_config_repr(
    github_config: GitHubAppConfig,
) -> None:
    assert "test-private-key" not in repr(github_config)
