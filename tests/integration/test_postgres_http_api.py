import os
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from pentagon.api.app import create_app
from pentagon.core.database import engine as application_engine
from pentagon.core.security import hash_password


@pytest.mark.asyncio
async def test_postgres_http_authentication_and_workspace_scope() -> None:
    admin_url = os.getenv("MIGRATION_DATABASE_URL")
    if not admin_url:
        pytest.skip("End-to-end PostgreSQL API test requires MIGRATION_DATABASE_URL.")

    user_a, user_b = uuid4(), uuid4()
    org_a, org_b = uuid4(), uuid4()
    workspace_a, workspace_b = uuid4(), uuid4()
    suffix = uuid4().hex
    email_a = f"executive-{suffix}@example.test"
    email_b = f"other-{suffix}@example.test"
    password = f"test-login-{suffix}-credential"
    admin_engine = create_async_engine(admin_url)
    app = create_app()

    try:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO users "
                    "(id, email, display_name, password_hash, is_active) "
                    "VALUES (:id, :email, :name, :password_hash, true)"
                ),
                [
                    {
                        "id": user_a,
                        "email": email_a,
                        "name": "Executive User",
                        "password_hash": hash_password(password),
                    },
                    {
                        "id": user_b,
                        "email": email_b,
                        "name": "Other User",
                        "password_hash": hash_password(password),
                    },
                ],
            )
            await connection.execute(
                text(
                    "INSERT INTO organisations (id, kind, legal_name, slug) "
                    "VALUES (:id, 'company', :name, :slug)"
                ),
                [
                    {
                        "id": org_a,
                        "name": "Executive Organisation",
                        "slug": f"exec-{suffix}",
                    },
                    {
                        "id": org_b,
                        "name": "Other Organisation",
                        "slug": f"other-{suffix}",
                    },
                ],
            )
            await connection.execute(
                text(
                    "INSERT INTO workspaces (id, organisation_id, name, slug) "
                    "VALUES (:id, :org_id, :name, :slug)"
                ),
                [
                    {
                        "id": workspace_a,
                        "org_id": org_a,
                        "name": "Executive Office",
                        "slug": f"office-{suffix}",
                    },
                    {
                        "id": workspace_b,
                        "org_id": org_b,
                        "name": "Other Workspace",
                        "slug": f"workspace-{suffix}",
                    },
                ],
            )
            await connection.execute(
                text(
                    "INSERT INTO organisation_memberships "
                    "(id, organisation_id, user_id, role_key, status) "
                    "VALUES (:id, :org_id, :user_id, 'owner', 'active')"
                ),
                [
                    {"id": uuid4(), "org_id": org_a, "user_id": user_a},
                    {"id": uuid4(), "org_id": org_b, "user_id": user_b},
                ],
            )
            await connection.execute(
                text(
                    "INSERT INTO workspace_memberships "
                    "(id, workspace_id, user_id, role_key, status) "
                    "VALUES (:id, :workspace_id, :user_id, 'owner', 'active')"
                ),
                [
                    {"id": uuid4(), "workspace_id": workspace_a, "user_id": user_a},
                    {"id": uuid4(), "workspace_id": workspace_b, "user_id": user_b},
                ],
            )

        async with AsyncClient(
            transport=ASGITransport(app=app),
            base_url="http://pentagon.test",
        ) as client:
            login = await client.post(
                "/api/v1/auth/token",
                json={"email": email_a.upper(), "password": password},
            )
            assert login.status_code == 200
            token = login.json()["access_token"]
            headers = {"Authorization": f"Bearer {token}"}

            me = await client.get("/api/v1/me", headers=headers)
            assert me.status_code == 200
            assert me.json()["id"] == str(user_a)

            reauth = await client.post(
                "/api/v1/auth/reauth",
                headers=headers,
                json={"password": password},
            )
            assert reauth.status_code == 200
            assert reauth.json() == {"reauthenticated": True}

            passkeys = await client.get("/api/v1/auth/passkeys", headers=headers)
            assert passkeys.status_code == 200
            assert passkeys.json() == []

            registration = await client.post(
                "/api/v1/auth/passkeys/registration/options",
                headers=headers,
                json={},
            )
            assert registration.status_code == 200
            registration_options = registration.json()
            assert registration_options["challenge_id"]
            assert registration_options["public_key"]["challenge"]

            invalid_registration = await client.post(
                "/api/v1/auth/passkeys/registration/verify",
                headers=headers,
                json={
                    "challenge_id": registration_options["challenge_id"],
                    "credential": {},
                    "name": "Test passkey",
                },
            )
            assert invalid_registration.status_code == 400
            replayed_registration = await client.post(
                "/api/v1/auth/passkeys/registration/verify",
                headers=headers,
                json={
                    "challenge_id": registration_options["challenge_id"],
                    "credential": {},
                    "name": "Test passkey",
                },
            )
            assert replayed_registration.status_code == 400

            no_passkey_step_up = await client.post(
                "/api/v1/auth/passkeys/authentication/options",
                headers=headers,
                json={},
            )
            assert no_passkey_step_up.status_code == 409

            organisations = await client.get("/api/v1/organisations", headers=headers)
            assert organisations.status_code == 200
            assert [item["id"] for item in organisations.json()] == [str(org_a)]

            workspaces = await client.get(
                f"/api/v1/organisations/{org_a}/workspaces",
                headers=headers,
            )
            assert workspaces.status_code == 200
            assert [item["id"] for item in workspaces.json()] == [str(workspace_a)]

            context = await client.get(
                "/api/v1/context",
                headers={
                    **headers,
                    "X-Organisation-ID": str(org_a),
                    "X-Workspace-ID": str(workspace_a),
                },
            )
            assert context.status_code == 200
            assert "organisation.manage" in context.json()["permissions"]
            assert "approval.decide" in context.json()["permissions"]

            cross_tenant = await client.get(
                "/api/v1/context",
                headers={
                    **headers,
                    "X-Organisation-ID": str(org_b),
                    "X-Workspace-ID": str(workspace_b),
                },
            )
            assert cross_tenant.status_code == 403

            cross_workspace = await client.get(
                "/api/v1/context",
                headers={
                    **headers,
                    "X-Organisation-ID": str(org_a),
                    "X-Workspace-ID": str(workspace_b),
                },
            )
            assert cross_workspace.status_code == 403

            original_refresh_token = login.json()["refresh_token"]
            rotated = await client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": original_refresh_token},
            )
            assert rotated.status_code == 200
            assert rotated.json()["refresh_token"] != original_refresh_token
            rotated_access = rotated.json()["access_token"]
            rotated_headers = {"Authorization": f"Bearer {rotated_access}"}
            assert (await client.get("/api/v1/me", headers=rotated_headers)).status_code == 200

            replay = await client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": original_refresh_token},
            )
            assert replay.status_code == 401
            assert (await client.get("/api/v1/me", headers=rotated_headers)).status_code == 401

            second_login = await client.post(
                "/api/v1/auth/token",
                json={"email": email_a, "password": password},
            )
            assert second_login.status_code == 200
            second_token = second_login.json()["access_token"]
            second_headers = {"Authorization": f"Bearer {second_token}"}

            logout_first = await client.post("/api/v1/auth/logout", headers=headers)
            assert logout_first.status_code == 200
            assert logout_first.json() == {"revoked": True}
            assert (await client.get("/api/v1/me", headers=headers)).status_code == 401

            second_session = await client.get("/api/v1/me", headers=second_headers)
            assert second_session.status_code == 200
            assert second_session.json()["id"] == str(user_a)

            logout_second = await client.post("/api/v1/auth/logout", headers=second_headers)
            assert logout_second.status_code == 200
            assert logout_second.json() == {"revoked": True}
            assert (await client.get("/api/v1/me", headers=second_headers)).status_code == 401
    finally:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM workspace_memberships WHERE user_id IN (:a, :b)"),
                {"a": user_a, "b": user_b},
            )
            await connection.execute(
                text("DELETE FROM organisation_memberships WHERE user_id IN (:a, :b)"),
                {"a": user_a, "b": user_b},
            )
            await connection.execute(
                text("DELETE FROM workspaces WHERE id IN (:a, :b)"),
                {"a": workspace_a, "b": workspace_b},
            )
            await connection.execute(
                text("DELETE FROM organisations WHERE id IN (:a, :b)"),
                {"a": org_a, "b": org_b},
            )
            await connection.execute(
                text("DELETE FROM users WHERE id IN (:a, :b)"),
                {"a": user_a, "b": user_b},
            )
        await admin_engine.dispose()
        await application_engine.dispose()
