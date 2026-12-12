from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.core.database import get_session
from pentagon.core.request_context import RequestContext
from pentagon.core.security import (
    create_access_token,
    decode_access_token_claims,
    verify_password,
)
from pentagon.identity.dependencies import get_current_user, get_request_context
from pentagon.identity.models import (
    AuthSession,
    Organisation,
    OrganisationMembership,
    User,
    Workspace,
    WorkspaceMembership,
)
from pentagon.identity.schemas import (
    OrganisationRead,
    RequestContextRead,
    TokenRequest,
    TokenResponse,
    UserRead,
    WorkspaceRead,
)

router = APIRouter(tags=["identity"])
_bearer = HTTPBearer(auto_error=False)


async def _set_auth_user_scope(session: AsyncSession, user_id: UUID) -> None:
    if session.get_bind().dialect.name == "postgresql":
        await session.execute(
            text("SELECT set_config('app.user_id', :user_id, true)"),
            {"user_id": str(user_id)},
        )


@router.post("/auth/token", response_model=TokenResponse)
async def issue_token(
    payload: TokenRequest,
    session: AsyncSession = Depends(get_session),
) -> TokenResponse:
    email = payload.email.strip().lower()

    if session.get_bind().dialect.name == "postgresql":
        result = await session.execute(
            text(
                "SELECT id, email, display_name, password_hash, is_active "
                "FROM public.authenticate_user(:email)"
            ),
            {"email": email},
        )
        user = result.mappings().one_or_none()
        if (
            user is None
            or not user["is_active"]
            or not verify_password(payload.password, user["password_hash"])
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        user_id = UUID(str(user["id"]))
    else:
        user = await session.scalar(select(User).where(User.email == email))
        if (
            user is None
            or not user.is_active
            or not verify_password(payload.password, user.password_hash)
        ):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid email or password.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        user_id = user.id

    session_id = uuid4()
    token, expires_in = create_access_token(user_id, session_id)
    expires_at = datetime.now(UTC) + timedelta(seconds=expires_in)
    await _set_auth_user_scope(session, user_id)
    session.add(AuthSession(id=session_id, user_id=user_id, expires_at=expires_at))
    await session.commit()
    return TokenResponse(access_token=token, expires_in=expires_in)


@router.post("/auth/logout")
async def revoke_session(
    credentials: HTTPAuthorizationCredentials | None = Depends(_bearer),
    session: AsyncSession = Depends(get_session),
) -> dict[str, bool]:
    if credentials is None or credentials.scheme.lower() != "bearer":
        return {"revoked": False}
    try:
        user_id, session_id = decode_access_token_claims(credentials.credentials)
    except (jwt.InvalidTokenError, ValueError, TypeError):
        return {"revoked": False}

    await _set_auth_user_scope(session, user_id)
    auth_session = await session.scalar(
        select(AuthSession)
        .where(AuthSession.id == session_id, AuthSession.user_id == user_id)
        .with_for_update()
    )
    if auth_session is None:
        return {"revoked": False}

    if auth_session.revoked_at is None:
        auth_session.revoked_at = datetime.now(UTC)
        auth_session.revoke_reason = "logout"
        await session.commit()
    return {"revoked": True}


@router.get("/me", response_model=UserRead)
async def read_me(user: User = Depends(get_current_user)) -> User:
    return user


@router.get("/organisations", response_model=list[OrganisationRead])
async def list_organisations(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[Organisation]:
    statement = (
        select(Organisation)
        .join(
            OrganisationMembership,
            OrganisationMembership.organisation_id == Organisation.id,
        )
        .where(
            OrganisationMembership.user_id == user.id,
            OrganisationMembership.status == "active",
            Organisation.status == "active",
        )
        .order_by(Organisation.legal_name)
    )
    return list((await session.scalars(statement)).all())


@router.get(
    "/organisations/{organisation_id}/workspaces",
    response_model=list[WorkspaceRead],
)
async def list_workspaces(
    organisation_id: UUID,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[Workspace]:
    membership = await session.scalar(
        select(OrganisationMembership).where(
            OrganisationMembership.organisation_id == organisation_id,
            OrganisationMembership.user_id == user.id,
            OrganisationMembership.status == "active",
        )
    )
    if membership is None:
        raise HTTPException(status_code=404, detail="Organisation not found.")

    statement = (
        select(Workspace)
        .join(
            WorkspaceMembership,
            WorkspaceMembership.workspace_id == Workspace.id,
        )
        .where(
            Workspace.organisation_id == organisation_id,
            WorkspaceMembership.user_id == user.id,
            WorkspaceMembership.status == "active",
            Workspace.status == "active",
        )
        .order_by(Workspace.name)
    )
    return list((await session.scalars(statement)).all())


@router.get("/context", response_model=RequestContextRead)
async def read_context(
    context: RequestContext = Depends(get_request_context),
) -> RequestContextRead:
    return RequestContextRead(
        user_id=context.user_id,
        organisation_id=context.organisation_id,
        workspace_id=context.workspace_id,
        organisation_role=context.organisation_role,
        workspace_role=context.workspace_role,
        permissions=sorted(context.permissions),
    )
