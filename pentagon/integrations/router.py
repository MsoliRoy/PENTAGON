from datetime import UTC, datetime
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.core.config import settings
from pentagon.core.database import get_session
from pentagon.core.request_context import RequestContext
from pentagon.governance.service import record_event
from pentagon.identity.dependencies import require_permission
from pentagon.integrations.github_client import (
    GitHubAppClient,
    GitHubAppConfig,
    GitHubIntegrationError,
    GitHubRepositoryNotAllowed,
)
from pentagon.integrations.github_schemas import (
    GitHubConnectionStatusRead,
    GitHubPullRequestsRead,
    GitHubWorkflowRunsRead,
)
from pentagon.integrations.schemas import (
    IntegrationCatalogRead,
    IntegrationRegister,
    IntegrationRegistrationRead,
)
from pentagon.integrations.service import (
    IntegrationAlreadyRegistered,
    list_integration_catalog,
    register_integration_plan,
)

router = APIRouter(tags=["integrations"])


def _github_client() -> GitHubAppClient:
    if not settings.pentagon_github_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The PENTAGON GitHub App read-only connector is not configured.",
        )
    private_key = settings.pentagon_github_app_private_key
    if private_key is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The PENTAGON GitHub App read-only connector is not configured.",
        )
    return GitHubAppClient(
        GitHubAppConfig(
            app_id=settings.pentagon_github_app_id or "",
            installation_id=settings.pentagon_github_installation_id or "",
            private_key=private_key.get_secret_value().replace("\\n", "\n"),
            allowed_repositories=frozenset(settings.pentagon_github_repository_list),
            timeout_seconds=float(settings.pentagon_github_timeout_seconds),
        )
    )


def _map_github_error(exc: GitHubIntegrationError) -> HTTPException:
    if isinstance(exc, GitHubRepositoryNotAllowed):
        return HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Repository is not approved for the PENTAGON GitHub integration.",
        )
    return HTTPException(
        status_code=status.HTTP_502_BAD_GATEWAY,
        detail="GitHub read failed. Verify the App installation, requested read permission and upstream availability.",
    )


async def _audit_github_read(
    session: AsyncSession,
    context: RequestContext,
    *,
    operation: str,
    repository: str,
    result_count: int,
) -> None:
    await record_event(
        session,
        context,
        event_type="integration.github.read",
        resource_type="github_repository",
        resource_id=uuid4(),
        metadata={
            "provider": "github",
            "operation": operation,
            "repository": repository,
            "access_mode": "read_only",
            "result_count": result_count,
            "correlation_id": str(context.correlation_id),
        },
    )
    await session.commit()


@router.get("/integrations", response_model=list[IntegrationCatalogRead])
async def get_integrations(
    context: RequestContext = Depends(require_permission("integration.read")),
    session: AsyncSession = Depends(get_session),
) -> list[IntegrationCatalogRead]:
    return await list_integration_catalog(session, context)


@router.post(
    "/integrations",
    response_model=IntegrationRegistrationRead,
    status_code=status.HTTP_201_CREATED,
)
async def register_integration(
    payload: IntegrationRegister,
    context: RequestContext = Depends(require_permission("integration.manage")),
    session: AsyncSession = Depends(get_session),
) -> IntegrationRegistrationRead:
    try:
        connection = await register_integration_plan(session, context, payload.system_key)
        await session.commit()
        await session.refresh(connection)
    except IntegrationAlreadyRegistered:
        await session.rollback()
        raise HTTPException(
            status_code=409,
            detail="This system is already registered in this workspace.",
        ) from None
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=409,
            detail="This system is already registered in this workspace.",
        ) from None

    return IntegrationRegistrationRead(
        id=connection.id,
        system_key=payload.system_key,
        status=connection.status,
        created_at=connection.created_at,
    )


@router.get("/integrations/github/status", response_model=GitHubConnectionStatusRead)
async def get_github_connection_status(
    context: RequestContext = Depends(require_permission("integration.github.read")),
) -> GitHubConnectionStatusRead:
    configured = settings.pentagon_github_configured
    return GitHubConnectionStatusRead(
        state="credentials_configured" if configured else "not_configured",
        repositories=(
            list(settings.pentagon_github_repository_list) if configured else []
        ),
        note=(
            "Server-side GitHub App credentials and a repository allowlist are present. "
            "Live access is verified only when a read request succeeds."
            if configured
            else "Configure a dedicated GitHub App, installation ID, private key and explicit repository allowlist."
        ),
    )


@router.get(
    "/integrations/github/{owner}/{repo}/pull-requests",
    response_model=GitHubPullRequestsRead,
)
async def list_github_pull_requests(
    owner: str,
    repo: str,
    state: Literal["open", "closed", "all"] = "open",
    per_page: int = Query(default=25, ge=1, le=50),
    context: RequestContext = Depends(require_permission("integration.github.read")),
    session: AsyncSession = Depends(get_session),
) -> GitHubPullRequestsRead:
    repository = f"{owner}/{repo}"
    client = _github_client()
    try:
        items = await client.list_pull_requests(
            repository,
            state=state,
            per_page=per_page,
        )
    except GitHubIntegrationError as exc:
        raise _map_github_error(exc) from None

    await _audit_github_read(
        session,
        context,
        operation="pull_requests.list",
        repository=repository,
        result_count=len(items),
    )
    return GitHubPullRequestsRead(
        repository=repository,
        retrieved_at=datetime.now(UTC),
        items=items,
    )


@router.get(
    "/integrations/github/{owner}/{repo}/workflow-runs",
    response_model=GitHubWorkflowRunsRead,
)
async def list_github_workflow_runs(
    owner: str,
    repo: str,
    per_page: int = Query(default=25, ge=1, le=50),
    context: RequestContext = Depends(require_permission("integration.github.read")),
    session: AsyncSession = Depends(get_session),
) -> GitHubWorkflowRunsRead:
    repository = f"{owner}/{repo}"
    client = _github_client()
    try:
        items = await client.list_workflow_runs(repository, per_page=per_page)
    except GitHubIntegrationError as exc:
        raise _map_github_error(exc) from None

    await _audit_github_read(
        session,
        context,
        operation="workflow_runs.list",
        repository=repository,
        result_count=len(items),
    )
    return GitHubWorkflowRunsRead(
        repository=repository,
        retrieved_at=datetime.now(UTC),
        items=items,
    )
