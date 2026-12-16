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
from pentagon.integrations.oxcart_client import (
    OxcartClientConfig,
    OxcartIntegrationError,
    OxcartReadOnlyClient,
    OxcartScopeNotGranted,
)
from pentagon.integrations.oxcart_schemas import (
    OxcartConnectionStatusRead,
    OxcartEvidenceRead,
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


def _require_oxcart_workspace(context: RequestContext) -> None:
    approved_workspace = settings.pentagon_oxcart_workspace_id
    if approved_workspace is not None and context.workspace_id != approved_workspace:
        # Do not disclose which workspace owns the configured OXCART identity.
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Integration not found.")


def _oxcart_client(context: RequestContext) -> OxcartReadOnlyClient:
    _require_oxcart_workspace(context)
    if not settings.pentagon_oxcart_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The PENTAGON OXCART read-only connection is not configured.",
        )
    secret = settings.pentagon_oxcart_client_secret
    if secret is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="The PENTAGON OXCART read-only connection is not configured.",
        )
    return OxcartReadOnlyClient(
        OxcartClientConfig(
            base_url=settings.pentagon_oxcart_base_url or "",
            client_id=settings.pentagon_oxcart_client_id or "",
            client_secret=secret.get_secret_value(),
            timeout_seconds=float(settings.pentagon_oxcart_timeout_seconds),
        )
    )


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
        registration = IntegrationRegistrationRead(
            id=connection.id,
            system_key=payload.system_key,
            status=connection.status,
            created_at=connection.created_at,
        )
        await session.commit()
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

    return registration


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



@router.get("/integrations/oxcart/status", response_model=OxcartConnectionStatusRead)
async def get_oxcart_connection_status(
    context: RequestContext = Depends(require_permission("integration.oxcart.read")),
) -> OxcartConnectionStatusRead:
    _require_oxcart_workspace(context)
    configured = settings.pentagon_oxcart_configured
    return OxcartConnectionStatusRead(
        state="credentials_configured" if configured else "not_configured",
        note=(
            "A server-side OXCART service identity is configured for this workspace. "
            "Live access is verified only when a read succeeds."
            if configured
            else "The workspace-bound OXCART client ID and secret have not been provisioned."
        ),
    )


@router.get("/integrations/oxcart/evidence", response_model=OxcartEvidenceRead)
async def read_oxcart_evidence(
    context: RequestContext = Depends(require_permission("integration.oxcart.read")),
    session: AsyncSession = Depends(get_session),
) -> OxcartEvidenceRead:
    try:
        async with _oxcart_client(context) as client:
            evidence = await client.read_evidence(
                correlation_id=str(context.correlation_id)
            )
    except OxcartScopeNotGranted:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The OXCART service identity does not have all approved read scopes.",
        ) from None
    except OxcartIntegrationError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="OXCART could not provide verified read-only evidence.",
        ) from None

    await record_event(
        session,
        context,
        event_type="integration.oxcart.read",
        resource_type="oxcart_evidence",
        resource_id=uuid4(),
        metadata={
            "provider": "oxcart",
            "access_mode": "read_only",
            "workspace_id": str(context.workspace_id),
            "projects_returned": len(evidence.projects),
            "work_items_returned": len(evidence.work_items),
            "projects_total": evidence.overview.projects_total,
            "work_items_total": evidence.overview.work_items_total,
            "source_generated_at": evidence.overview.generated_at.isoformat(),
            "retrieved_at": evidence.retrieved_at.isoformat(),
            "correlation_id": str(context.correlation_id),
        },
    )
    await session.commit()
    return evidence
