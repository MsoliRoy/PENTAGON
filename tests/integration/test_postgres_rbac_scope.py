"""End-to-end authorisation boundary tests for mixed organisation/workspace roles.

These tests reproduce the D-02 escalation (organisation ``member`` + workspace
``viewer``) and pin the scope-aware resolution that fixes it. They require a
migrated PostgreSQL database, matching the other ``test_postgres_*`` suites.
"""

import os
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from pentagon.api.app import create_app
from pentagon.core.database import engine as application_engine
from pentagon.core.security import hash_password

PRINCIPALS = {
    # key: (organisation role, workspace role, expected objective.create, expected organisation.manage)
    "member_viewer": ("member", "viewer", False, False, False),
    "member_owner": ("member", "owner", True, False, True),
    "owner_viewer": ("owner", "viewer", False, True, False),
    "viewer_owner": ("viewer", "owner", True, False, True),
    "admin_viewer": ("admin", "viewer", False, False, False),
    "member_admin": ("member", "admin", True, False, True),
    "viewer_viewer": ("viewer", "viewer", False, False, False),
    "rogue_viewer": ("unexpected-role", "viewer", False, False, False),
    "member_rogue": ("member", "unexpected-role", False, False, False),
}


@pytest.mark.asyncio
async def test_mixed_role_boundaries_do_not_escalate_privilege() -> None:
    admin_url = os.getenv("MIGRATION_DATABASE_URL")
    if not admin_url:
        pytest.skip("End-to-end PostgreSQL API test requires MIGRATION_DATABASE_URL.")

    org_id, workspace_id = uuid4(), uuid4()
    other_org_id, other_workspace_id = uuid4(), uuid4()
    suffix = uuid4().hex
    password = f"rbac-scope-{suffix}-credential"
    password_hash = hash_password(password)
    admin_engine = create_async_engine(admin_url)
    app = create_app()
    users: dict[str, object] = {}

    try:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO organisations (id, kind, legal_name, slug) "
                    "VALUES (:id, 'company', :name, :slug)"
                ),
                [
                    {"id": org_id, "name": "Scope Organisation", "slug": f"scope-{suffix}"},
                    {"id": other_org_id, "name": "Other Organisation", "slug": f"other-{suffix}"},
                ],
            )
            await connection.execute(
                text(
                    "INSERT INTO workspaces (id, organisation_id, name, slug) "
                    "VALUES (:id, :org_id, :name, :slug)"
                ),
                [
                    {
                        "id": workspace_id,
                        "org_id": org_id,
                        "name": "Scope Workspace",
                        "slug": f"scope-{suffix}",
                    },
                    {
                        "id": other_workspace_id,
                        "org_id": other_org_id,
                        "name": "Other Workspace",
                        "slug": f"other-{suffix}",
                    },
                ],
            )

            for key, (organisation_role, workspace_role, _, _, _) in PRINCIPALS.items():
                user_id = uuid4()
                users[key] = user_id
                await connection.execute(
                    text(
                        "INSERT INTO users "
                        "(id, email, display_name, password_hash, is_active, is_platform_admin) "
                        "VALUES (:id, :email, :name, :password_hash, true, false)"
                    ),
                    {
                        "id": user_id,
                        "email": f"{key}-{suffix}@example.test",
                        "name": f"Principal {key}",
                        "password_hash": password_hash,
                    },
                )
                await connection.execute(
                    text(
                        "INSERT INTO organisation_memberships "
                        "(id, organisation_id, user_id, role_key, status) "
                        "VALUES (:id, :org_id, :user_id, :role_key, 'active')"
                    ),
                    {
                        "id": uuid4(),
                        "org_id": org_id,
                        "user_id": user_id,
                        "role_key": organisation_role,
                    },
                )
                await connection.execute(
                    text(
                        "INSERT INTO workspace_memberships "
                        "(id, workspace_id, user_id, role_key, status) "
                        "VALUES (:id, :workspace_id, :user_id, :role_key, 'active')"
                    ),
                    {
                        "id": uuid4(),
                        "workspace_id": workspace_id,
                        "user_id": user_id,
                        "role_key": workspace_role,
                    },
                )

            platform_admin_id = uuid4()
            users["platform_admin"] = platform_admin_id
            await connection.execute(
                text(
                    "INSERT INTO users "
                    "(id, email, display_name, password_hash, is_active, is_platform_admin) "
                    "VALUES (:id, :email, :name, :password_hash, true, true)"
                ),
                {
                    "id": platform_admin_id,
                    "email": f"platform-admin-{suffix}@example.test",
                    "name": "Platform Administrator",
                    "password_hash": password_hash,
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO organisation_memberships "
                    "(id, organisation_id, user_id, role_key, status) "
                    "VALUES (:id, :org_id, :user_id, 'viewer', 'active')"
                ),
                {"id": uuid4(), "org_id": org_id, "user_id": platform_admin_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO workspace_memberships "
                    "(id, workspace_id, user_id, role_key, status) "
                    "VALUES (:id, :workspace_id, :user_id, 'viewer', 'active')"
                ),
                {"id": uuid4(), "workspace_id": workspace_id, "user_id": platform_admin_id},
            )

        headers_for_scope = {
            "X-Organisation-ID": str(org_id),
            "X-Workspace-ID": str(workspace_id),
        }

        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://pentagon.test",
        ) as client:
            for key, (
                organisation_role,
                workspace_role,
                can_create,
                can_manage_organisation,
                can_read_metrics,
            ) in PRINCIPALS.items():
                login = await client.post(
                    "/api/v1/auth/token",
                    json={"email": f"{key}-{suffix}@example.test", "password": password},
                )
                assert login.status_code == 200, key
                headers = {
                    "Authorization": f"Bearer {login.json()['access_token']}",
                    **headers_for_scope,
                }

                context = await client.get("/api/v1/context", headers=headers)
                assert context.status_code == 200, key
                body = context.json()
                assert body["organisation_role"] == organisation_role, key
                assert body["workspace_role"] == workspace_role, key
                permissions = set(body["permissions"])
                assert ("objective.create" in permissions) is can_create, (
                    key,
                    organisation_role,
                    workspace_role,
                    sorted(permissions),
                )
                assert (
                    "organisation.manage" in permissions
                ) is can_manage_organisation, (key, sorted(permissions))

                metrics = await client.get("/api/v1/engineering/metrics", headers=headers)
                if can_read_metrics:
                    assert metrics.status_code == 200, (key, metrics.status_code, metrics.text)
                else:
                    assert metrics.status_code == 403, (key, metrics.status_code, metrics.text)
                    assert metrics.json()["detail"] == "Permission denied."

                created = await client.post(
                    "/api/v1/objectives",
                    headers=headers,
                    json={
                        "title": f"RBAC probe {key}",
                        "description": "Authorisation boundary probe",
                    },
                )
                if can_create:
                    assert created.status_code == 201, (key, created.text)
                else:
                    assert created.status_code == 403, (key, created.status_code, created.text)
                    assert created.json()["detail"] == "Permission denied."

                if key == "member_viewer":
                    # The exact D-02 escalation must be impossible even though the
                    # same principal can still read the workspace.
                    assert permissions == {
                        "organisation.read",
                        "workspace.read",
                        "objective.read",
                        "task.read",
                        "agent.read",
                        "foresight.run.read",
                        "approval.read",
                        "integration.read",
                        "audit.read",
                    }, sorted(permissions)
                    read = await client.get("/api/v1/objectives", headers=headers)
                    assert read.status_code == 200

                if key == "owner_viewer":
                    # Organisation authority survives, workspace write authority does not.
                    assert body["organisation_role"] == "owner"
                    assert permissions == {
                        "organisation.read",
                        "organisation.manage",
                        "workspace.read",
                        "objective.read",
                        "task.read",
                        "agent.read",
                        "foresight.run.read",
                        "approval.read",
                        "integration.read",
                        "audit.read",
                    }, sorted(permissions)
                    read = await client.get("/api/v1/objectives", headers=headers)
                    assert read.status_code == 200

                cross_tenant = await client.get(
                    "/api/v1/context",
                    headers={
                        "Authorization": headers["Authorization"],
                        "X-Organisation-ID": str(other_org_id),
                        "X-Workspace-ID": str(other_workspace_id),
                    },
                )
                assert cross_tenant.status_code == 403, key

                mismatched_scope = await client.get(
                    "/api/v1/context",
                    headers={
                        "Authorization": headers["Authorization"],
                        "X-Organisation-ID": str(org_id),
                        "X-Workspace-ID": str(other_workspace_id),
                    },
                )
                assert mismatched_scope.status_code == 403, key

            platform_admin_login = await client.post(
                "/api/v1/auth/token",
                json={
                    "email": f"platform-admin-{suffix}@example.test",
                    "password": password,
                },
            )
            assert platform_admin_login.status_code == 200
            platform_admin_headers = {
                "Authorization": f"Bearer {platform_admin_login.json()['access_token']}",
                **headers_for_scope,
            }
            platform_admin_context = await client.get(
                "/api/v1/context", headers=platform_admin_headers
            )
            assert platform_admin_context.status_code == 200
            assert "*" in platform_admin_context.json()["permissions"]
            platform_admin_create = await client.post(
                "/api/v1/objectives",
                headers=platform_admin_headers,
                json={"title": "Platform admin probe"},
            )
            assert platform_admin_create.status_code == 201
    finally:
        await admin_engine.dispose()
        # The global application engine pools connections per event loop; each
        # test runs in its own loop, so it must be disposed here as well or the
        # next test inherits sockets bound to this closed loop.
        await application_engine.dispose()
