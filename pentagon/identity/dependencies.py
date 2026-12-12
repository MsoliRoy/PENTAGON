from uuid import UUID

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.core.database import get_session
from pentagon.core.request_context import RequestContext
from pentagon.core.security import decode_access_token
from pentagon.identity.models import (
    OrganisationMembership,
    User,
    Workspace,
    WorkspaceMembership,
)
from pentagon.identity.permissions import has_permission, permissions_for_roles

_bearer = HTTPBearer(auto_error=False)


async def get_current_user(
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
        user_id = decode_access_token(credentials.credentials)
    except (jwt.InvalidTokenError, ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from None

    user = await session.get(User, user_id)
    if user is None or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or inactive account.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    # Set identity before any RLS-protected membership or tenant query.
    await session.execute(
        text("SELECT set_config('app.user_id', :user_id, true)"),
        {"user_id": str(user.id)},
    )
    return user


async def get_request_context(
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
        org_id = UUID(organisation_id)
        ws_id = UUID(workspace_id)
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid organisation or workspace identifier.") from None

    org_membership = await session.scalar(
        select(OrganisationMembership).where(
            OrganisationMembership.organisation_id == org_id,
            OrganisationMembership.user_id == current_user.id,
            OrganisationMembership.status == "active",
        )
    )
    if org_membership is None:
        raise HTTPException(status_code=403, detail="Requested workspace is not accessible.")

    workspace_membership = await session.scalar(
        select(WorkspaceMembership).where(
            WorkspaceMembership.workspace_id == ws_id,
            WorkspaceMembership.user_id == current_user.id,
            WorkspaceMembership.status == "active",
        )
    )
    workspace = await session.scalar(
        select(Workspace).where(
            Workspace.id == ws_id,
            Workspace.organisation_id == org_id,
            Workspace.status == "active",
        )
    )
    if workspace_membership is None or workspace is None:
        raise HTTPException(status_code=403, detail="Requested workspace is not accessible.")

    await session.execute(
        text("SELECT set_config('app.organisation_id', :org_id, true)"),
        {"org_id": str(org_id)},
    )
    await session.execute(
        text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
        {"workspace_id": str(ws_id)},
    )

    roles = {org_membership.role_key, workspace_membership.role_key}
    if current_user.is_platform_admin:
        roles.add("platform_admin")

    return RequestContext(
        user_id=current_user.id,
        organisation_id=org_id,
        workspace_id=ws_id,
        organisation_role=org_membership.role_key,
        workspace_role=workspace_membership.role_key,
        permissions=permissions_for_roles(roles),
    )


def require_permission(permission: str):
    async def dependency(
        context: RequestContext = Depends(get_request_context),
    ) -> RequestContext:
        if not has_permission(context.permissions, permission):
            raise HTTPException(status_code=403, detail="Permission denied.")
        return context

    return dependency
