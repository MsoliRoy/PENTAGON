"""PostgreSQL acceptance tests for identity lifecycle and workspace revocation.

These tests run through the real FastAPI routes using the restricted application
role. A separate migration/admin connection only seeds and removes fixture data.
"""

import os
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from pentagon.api.app import create_app
from pentagon.core.config import settings
from pentagon.core.database import engine as application_engine
from pentagon.core.security import hash_password


def _scope_headers(access_token: str, organisation_id, workspace_id) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {access_token}",
        "X-Organisation-ID": str(organisation_id),
        "X-Workspace-ID": str(workspace_id),
    }


@pytest.mark.asyncio
async def test_postgres_refresh_reuse_and_logout_revoke_live_sessions() -> None:
    admin_url = os.getenv("MIGRATION_DATABASE_URL")
    if not admin_url:
        pytest.skip("Identity lifecycle acceptance requires MIGRATION_DATABASE_URL.")

    user_id = uuid4()
    suffix = uuid4().hex
    email = f"identity-lifecycle-{suffix}@example.test"
    password = f"identity-lifecycle-{suffix}-StrongPassword"
    admin_engine = create_async_engine(admin_url)

    try:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO users "
                    "(id, email, display_name, password_hash, is_active, is_platform_admin) "
                    "VALUES (:id, :email, 'Identity Lifecycle Test', :password_hash, true, false)"
                ),
                {"id": user_id, "email": email, "password_hash": hash_password(password)},
            )

        async with AsyncClient(
            transport=ASGITransport(app=create_app()),
            base_url="https://pentagon.test",
        ) as client:
            invalid_login = await client.post(
                "/api/v1/auth/token",
                json={"email": email, "password": "incorrect-password"},
            )
            assert invalid_login.status_code == 401

            login = await client.post(
                "/api/v1/auth/token",
                headers={"User-Agent": "PENTAGON acceptance test"},
                json={"email": email, "password": password},
            )
            assert login.status_code == 200
            first_tokens = login.json()
            assert first_tokens["access_token"]
            assert first_tokens["refresh_token"]
            assert (await client.get(
                "/api/v1/me",
                headers={"Authorization": f"Bearer {first_tokens['access_token']}"},
            )).status_code == 200

            rotated = await client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": first_tokens["refresh_token"]},
            )
            assert rotated.status_code == 200
            second_tokens = rotated.json()
            assert second_tokens["refresh_token"] != first_tokens["refresh_token"]
            assert (await client.get(
                "/api/v1/me",
                headers={"Authorization": f"Bearer {second_tokens['access_token']}"},
            )).status_code == 200

            # Replaying the old refresh token is a reuse signal: the entire
            # server-side session must be revoked, including its newest access token.
            replay = await client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": first_tokens["refresh_token"]},
            )
            assert replay.status_code == 401
            revoked_access = await client.get(
                "/api/v1/me",
                headers={"Authorization": f"Bearer {second_tokens['access_token']}"},
            )
            assert revoked_access.status_code == 401

            # A fresh login creates a separate session; logout must revoke it
            # immediately and invalidate both bearer and refresh credentials.
            second_login = await client.post(
                "/api/v1/auth/token",
                json={"email": email, "password": password},
            )
            assert second_login.status_code == 200
            logout_tokens = second_login.json()
            logout = await client.post(
                "/api/v1/auth/logout",
                headers={"Authorization": f"Bearer {logout_tokens['access_token']}"},
            )
            assert logout.status_code == 200
            assert logout.json() == {"revoked": True}

            after_logout = await client.get(
                "/api/v1/me",
                headers={"Authorization": f"Bearer {logout_tokens['access_token']}"},
            )
            assert after_logout.status_code == 401
            refresh_after_logout = await client.post(
                "/api/v1/auth/refresh",
                json={"refresh_token": logout_tokens["refresh_token"]},
            )
            assert refresh_after_logout.status_code == 401

        async with admin_engine.connect() as connection:
            reasons = await connection.execute(
                text(
                    "SELECT revoke_reason FROM auth_sessions "
                    "WHERE user_id = :user_id AND revoked_at IS NOT NULL"
                ),
                {"user_id": user_id},
            )
            revoke_reasons = {row[0] for row in reasons.all()}
        assert "refresh_reuse" in revoke_reasons
        assert "logout" in revoke_reasons

    finally:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM users WHERE id = :user_id"),
                {"user_id": user_id},
            )
        await application_engine.dispose()
        await admin_engine.dispose()


@pytest.mark.asyncio
async def test_postgres_passkey_registration_challenges_are_session_bound_and_one_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    admin_url = os.getenv("MIGRATION_DATABASE_URL")
    if not admin_url:
        pytest.skip("Passkey acceptance requires MIGRATION_DATABASE_URL.")

    monkeypatch.setattr(settings, "webauthn_rp_id", "pentagon.test")
    monkeypatch.setattr(settings, "webauthn_origin", "https://pentagon.test")
    monkeypatch.setattr(settings, "webauthn_rp_name", "PENTAGON Acceptance")

    user_id = uuid4()
    suffix = uuid4().hex
    email = f"passkey-challenge-{suffix}@example.test"
    password = f"passkey-challenge-{suffix}-StrongPassword"
    admin_engine = create_async_engine(admin_url)

    try:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO users "
                    "(id, email, display_name, password_hash, is_active, is_platform_admin) "
                    "VALUES (:id, :email, 'Passkey Challenge Test', :password_hash, true, false)"
                ),
                {"id": user_id, "email": email, "password_hash": hash_password(password)},
            )

        async with AsyncClient(
            transport=ASGITransport(app=create_app()),
            base_url="https://pentagon.test",
        ) as client:
            first_login = await client.post(
                "/api/v1/auth/token",
                json={"email": email, "password": password},
            )
            assert first_login.status_code == 200
            first_access = first_login.json()["access_token"]
            first_headers = {"Authorization": f"Bearer {first_access}"}

            passkeys = await client.get("/api/v1/auth/passkeys", headers=first_headers)
            assert passkeys.status_code == 200
            assert passkeys.json() == []

            options = await client.post(
                "/api/v1/auth/passkeys/registration/options",
                headers=first_headers,
            )
            assert options.status_code == 200
            challenge_id = options.json()["challenge_id"]
            assert options.json()["public_key"]["challenge"]

            second_login = await client.post(
                "/api/v1/auth/token",
                json={"email": email, "password": password},
            )
            assert second_login.status_code == 200
            second_headers = {
                "Authorization": f"Bearer {second_login.json()['access_token']}"
            }

            # A challenge created in session A cannot be consumed from session B,
            # even when both sessions belong to the same user.
            cross_session = await client.post(
                "/api/v1/auth/passkeys/registration/verify",
                headers=second_headers,
                json={"challenge_id": challenge_id, "credential": {}, "name": "Rejected"},
            )
            assert cross_session.status_code == 400
            assert "challenge" in cross_session.json()["detail"].lower()

            # Malformed authenticator evidence in the owning session consumes the
            # challenge before cryptographic verification; replay must then fail.
            malformed = await client.post(
                "/api/v1/auth/passkeys/registration/verify",
                headers=first_headers,
                json={"challenge_id": challenge_id, "credential": {}, "name": "Malformed"},
            )
            assert malformed.status_code == 400
            assert malformed.json()["detail"] == "Passkey registration verification failed."

            replay = await client.post(
                "/api/v1/auth/passkeys/registration/verify",
                headers=first_headers,
                json={"challenge_id": challenge_id, "credential": {}, "name": "Replay"},
            )
            assert replay.status_code == 400
            assert "challenge" in replay.json()["detail"].lower()

        async with admin_engine.connect() as connection:
            consumed = await connection.scalar(
                text(
                    "SELECT consumed_at FROM webauthn_challenges "
                    "WHERE id = CAST(:challenge_id AS uuid) AND user_id = :user_id"
                ),
                {"challenge_id": challenge_id, "user_id": user_id},
            )
        assert consumed is not None

    finally:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM users WHERE id = :user_id"),
                {"user_id": user_id},
            )
        await application_engine.dispose()
        await admin_engine.dispose()


@pytest.mark.asyncio
async def test_postgres_workspace_switching_stops_immediately_after_membership_revocation() -> None:
    admin_url = os.getenv("MIGRATION_DATABASE_URL")
    if not admin_url:
        pytest.skip("Workspace acceptance requires MIGRATION_DATABASE_URL.")

    user_id = uuid4()
    organisation_id = uuid4()
    workspace_a_id, workspace_b_id = uuid4(), uuid4()
    suffix = uuid4().hex
    email = f"workspace-switch-{suffix}@example.test"
    password = f"workspace-switch-{suffix}-StrongPassword"
    admin_engine = create_async_engine(admin_url)

    try:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO users "
                    "(id, email, display_name, password_hash, is_active, is_platform_admin) "
                    "VALUES (:id, :email, 'Workspace Switch Test', :password_hash, true, false)"
                ),
                {"id": user_id, "email": email, "password_hash": hash_password(password)},
            )
            await connection.execute(
                text(
                    "INSERT INTO organisations (id, kind, legal_name, slug, status) "
                    "VALUES (:id, 'company', 'Workspace Switch Org', :slug, 'active')"
                ),
                {"id": organisation_id, "slug": f"workspace-switch-{suffix}"},
            )
            await connection.execute(
                text(
                    "INSERT INTO workspaces (id, organisation_id, name, slug, status) VALUES "
                    "(:a, :org, 'Workspace A', :slug_a, 'active'), "
                    "(:b, :org, 'Workspace B', :slug_b, 'active')"
                ),
                {
                    "a": workspace_a_id,
                    "b": workspace_b_id,
                    "org": organisation_id,
                    "slug_a": f"workspace-a-{suffix}",
                    "slug_b": f"workspace-b-{suffix}",
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO organisation_memberships "
                    "(id, organisation_id, user_id, role_key, status) "
                    "VALUES (:id, :org, :user, 'owner', 'active')"
                ),
                {"id": uuid4(), "org": organisation_id, "user": user_id},
            )
            await connection.execute(
                text(
                    "INSERT INTO workspace_memberships "
                    "(id, workspace_id, user_id, role_key, status) VALUES "
                    "(:a_id, :a, :user, 'owner', 'active'), "
                    "(:b_id, :b, :user, 'owner', 'active')"
                ),
                {
                    "a_id": uuid4(),
                    "a": workspace_a_id,
                    "b_id": uuid4(),
                    "b": workspace_b_id,
                    "user": user_id,
                },
            )

        async with AsyncClient(
            transport=ASGITransport(app=create_app()),
            base_url="https://pentagon.test",
        ) as client:
            login = await client.post(
                "/api/v1/auth/token",
                json={"email": email, "password": password},
            )
            assert login.status_code == 200
            access = login.json()["access_token"]
            organisation_headers = {
                "Authorization": f"Bearer {access}",
            }
            organisations = await client.get(
                "/api/v1/organisations",
                headers=organisation_headers,
            )
            assert organisations.status_code == 200
            assert [item["id"] for item in organisations.json()] == [str(organisation_id)]

            discovered = await client.get(
                f"/api/v1/organisations/{organisation_id}/workspaces",
                headers=organisation_headers,
            )
            assert discovered.status_code == 200
            assert {item["id"] for item in discovered.json()} == {
                str(workspace_a_id), str(workspace_b_id)
            }

            context_a = await client.get(
                "/api/v1/context",
                headers=_scope_headers(access, organisation_id, workspace_a_id),
            )
            context_b = await client.get(
                "/api/v1/context",
                headers=_scope_headers(access, organisation_id, workspace_b_id),
            )
            assert context_a.status_code == 200
            assert context_b.status_code == 200
            assert context_a.json()["workspace_id"] == str(workspace_a_id)
            assert context_b.json()["workspace_id"] == str(workspace_b_id)

            async with admin_engine.begin() as connection:
                await connection.execute(
                    text(
                        "UPDATE workspace_memberships SET status = 'revoked' "
                        "WHERE workspace_id = :workspace_id AND user_id = :user_id"
                    ),
                    {"workspace_id": workspace_b_id, "user_id": user_id},
                )

            # Workspace discovery and request-context resolution must observe
            # membership revocation immediately, without requiring token expiry.
            after_revocation = await client.get(
                f"/api/v1/organisations/{organisation_id}/workspaces",
                headers=organisation_headers,
            )
            assert after_revocation.status_code == 200
            assert [item["id"] for item in after_revocation.json()] == [str(workspace_a_id)]

            revoked_context = await client.get(
                "/api/v1/context",
                headers=_scope_headers(access, organisation_id, workspace_b_id),
            )
            assert revoked_context.status_code == 403

            revoked_metrics = await client.get(
                "/api/v1/engineering/metrics",
                headers=_scope_headers(access, organisation_id, workspace_b_id),
            )
            assert revoked_metrics.status_code == 403

            still_authorised = await client.get(
                "/api/v1/context",
                headers=_scope_headers(access, organisation_id, workspace_a_id),
            )
            assert still_authorised.status_code == 200

    finally:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text(
                    "DELETE FROM workspace_memberships "
                    "WHERE workspace_id IN (:a, :b) AND user_id = :user_id"
                ),
                {"a": workspace_a_id, "b": workspace_b_id, "user_id": user_id},
            )
            await connection.execute(
                text(
                    "DELETE FROM organisation_memberships "
                    "WHERE organisation_id = :org_id AND user_id = :user_id"
                ),
                {"org_id": organisation_id, "user_id": user_id},
            )
            await connection.execute(
                text("DELETE FROM workspaces WHERE id IN (:a, :b)"),
                {"a": workspace_a_id, "b": workspace_b_id},
            )
            await connection.execute(
                text("DELETE FROM organisations WHERE id = :org_id"),
                {"org_id": organisation_id},
            )
            await connection.execute(
                text("DELETE FROM users WHERE id = :user_id"),
                {"user_id": user_id},
            )
        await application_engine.dispose()
        await admin_engine.dispose()
