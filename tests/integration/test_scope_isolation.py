from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.identity.dependencies import resolve_request_context
from pentagon.identity.models import (
    Organisation,
    OrganisationMembership,
    User,
    Workspace,
    WorkspaceMembership,
)


@pytest.mark.asyncio
async def test_user_can_resolve_only_assigned_workspace(db_session: AsyncSession) -> None:
    user_a = User(
        email="a@example.test",
        display_name="User A",
        password_hash="not-used-in-this-test",
        is_platform_admin=False,
    )
    user_b = User(
        email="b@example.test",
        display_name="User B",
        password_hash="not-used-in-this-test",
        is_platform_admin=False,
    )
    org_a = Organisation(kind="personal", legal_name="Personal A", slug="personal-a")
    org_b = Organisation(kind="company", legal_name="Company B", slug="company-b")
    db_session.add_all([user_a, user_b, org_a, org_b])
    await db_session.flush()

    workspace_a = Workspace(
        organisation_id=org_a.id,
        name="A workspace",
        slug="workspace-a",
    )
    workspace_b = Workspace(
        organisation_id=org_b.id,
        name="B workspace",
        slug="workspace-b",
    )
    db_session.add_all([workspace_a, workspace_b])
    await db_session.flush()

    db_session.add_all(
        [
            OrganisationMembership(
                organisation_id=org_a.id,
                user_id=user_a.id,
                role_key="owner",
                status="active",
            ),
            WorkspaceMembership(
                workspace_id=workspace_a.id,
                user_id=user_a.id,
                role_key="owner",
                status="active",
            ),
            OrganisationMembership(
                organisation_id=org_b.id,
                user_id=user_b.id,
                role_key="owner",
                status="active",
            ),
            WorkspaceMembership(
                workspace_id=workspace_b.id,
                user_id=user_b.id,
                role_key="owner",
                status="active",
            ),
        ]
    )
    await db_session.flush()

    context = await resolve_request_context(user_a, db_session, org_a.id, workspace_a.id)
    assert context.organisation_id == org_a.id
    assert context.workspace_id == workspace_a.id
    assert "organisation.manage" in context.permissions

    with pytest.raises(HTTPException) as denied:
        await resolve_request_context(user_a, db_session, org_b.id, workspace_b.id)
    assert denied.value.status_code == 403

    with pytest.raises(HTTPException) as mismatched:
        await resolve_request_context(user_a, db_session, org_a.id, workspace_b.id)
    assert mismatched.value.status_code == 403
