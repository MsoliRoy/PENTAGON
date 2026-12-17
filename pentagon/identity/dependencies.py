from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from fastapi import Depends, Header, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.core.config import settings
from pentagon.core.database import get_session
from pentagon.core.request_context import RequestContext
from pentagon.core.security import decode_access_token_claims
from pentagon.identity.models import (
    AuthSession,
    OrganisationMembership,
    User,
    Workspace,
    WorkspaceMembership,
)
from pentagon.identity.permissions import (
    PLATFORM_ADMIN_PERMISSIONS,
    has_permission,
    permissions_for_scope,
)

_bearer = HTTPBearer(auto_error=False)


async def _set_user_scope(session: AsyncSession, user_id: UUID) -> None:
    if session.get_bind().dialect.name == "postgresql":
        await session.execute(
            text("SELECT set_config('app.user_id', :user_id, true)"),
            {"user_id": str(user_id)},
        )


async def get_current_user(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: AsyncSession = Depends(get_session),
) -> User:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        user_id, session_id = decode_access_token_claims(credentials.credentials)
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None

    await _set_user_scope(session, user_id)
    active_session = await session.scalar(
        select(AuthSession).where(
            AuthSession.id == session_id,
            AuthSession.user_id == user_id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > datetime.now(UTC),
        )
    )
    if active_session is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session is expired or has been revoked.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    user = await session.get(User, user_id)
    request.state.auth_session_id = session_id
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or inactive account.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


async def resolve_request_context(
    current_user: User,
    session: AsyncSession,
    organisation_id: UUID,
    workspace_id: UUID,
    *,
    correlation_id: str | None = None,
) -> RequestContext:
    await _set_user_scope(session, current_user.id)
    org_membership = await session.scalar(
        select(OrganisationMembership).where(
            OrganisationMembership.organisation_id == organisation_id,
            OrganisationMembership.user_id == current_user.id,
            OrganisationMembership.status == "active",
        )
    )
    if org_membership is None:
        raise HTTPException(status_code=403, detail="Requested workspace is not accessible.")

    workspace_membership = await session.scalar(
        select(WorkspaceMembership).where(
            WorkspaceMembership.workspace_id == workspace_id,
            WorkspaceMembership.user_id == current_user.id,
            WorkspaceMembership.status == "active",
        )
    )
    workspace = await session.scalar(
        select(Workspace).where(
            Workspace.id == workspace_id,
            Workspace.organisation_id == organisation_id,
            Workspace.status == "active",
        )
    )
    if workspace_membership is None or workspace is None:
        raise HTTPException(status_code=403, detail="Requested workspace is not accessible.")

    if session.get_bind().dialect.name == "postgresql":
        await session.execute(
            text("SELECT set_config('app.organisation_id', :org_id, true)"),
            {"org_id": str(organisation_id)},
        )
        await session.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": str(workspace_id)},
        )

    permissions = permissions_for_scope(
        organisation_role=org_membership.role_key,
        workspace_role=workspace_membership.role_key,
    )
    if current_user.is_platform_admin:
        permissions = permissions | PLATFORM_ADMIN_PERMISSIONS
    return RequestContext(
        user_id=current_user.id,
        organisation_id=organisation_id,
        workspace_id=workspace_id,
        organisation_role=org_membership.role_key,
        workspace_role=workspace_membership.role_key,
        correlation_id=correlation_id or uuid4().hex,
        permissions=permissions,
    )


async def get_request_context(
    request: Request,
    current_user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
    organisation_id: str | None = Header(default=None, alias="X-Organisation-ID"),
    workspace_id: str | None = Header(default=None, alias="X-Workspace-ID"),
) -> RequestContext:
    if not organisation_id or not workspace_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Active organisation and workspace headers are required.",
        )
    try:
        org_id, ws_id = UUID(organisation_id), UUID(workspace_id)
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid organisation or workspace identifier.",
        ) from None
    correlation_id = str(getattr(request.state, "correlation_id", "")) or "unknown"
    return await resolve_request_context(
        current_user,
        session,
        org_id,
        ws_id,
        correlation_id=correlation_id,
    )


def require_permission(permission: str):
    async def dependency(
        request: Request,
        context: RequestContext = Depends(get_request_context),
        current_user: User = Depends(get_current_user),
        session: AsyncSession = Depends(get_session),
    ) -> RequestContext:
        if not has_permission(context.permissions, permission):
            raise HTTPException(status_code=403, detail="Permission denied.")
        sensitive_permissions = {
            "approval.decide",
            "policy.manage",
            "agent.run.worker_manage",
            "foresight.worker.manage",
            "foresight.run.reconcile",
            "integration.manage",
            "integration.github.read",
            "integration.oxcart.read",
        }
        if settings.require_mfa_for_sensitive_actions and permission in sensitive_permissions:
            session_id = getattr(request.state, "auth_session_id", None)
            auth_session = await session.scalar(
                select(AuthSession).where(
                    AuthSession.id == session_id,
                    AuthSession.user_id == current_user.id,
                    AuthSession.revoked_at.is_(None),
                    AuthSession.expires_at > datetime.now(UTC),
                )
            )
            verified_at = auth_session.mfa_verified_at if auth_session else None
            if verified_at is None or verified_at < datetime.now(UTC) - timedelta(minutes=5):
                raise HTTPException(
                    status_code=403,
                    detail="A recent passkey verification is required for this action.",
                )
        return context

    return dependency
