import os
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


@pytest.mark.asyncio
async def test_postgres_rls_hides_other_organisations_users_and_workspaces() -> None:
    admin_url = os.getenv("MIGRATION_DATABASE_URL")
    app_url = os.getenv("PENTAGON_TEST_APP_DATABASE_URL")
    if not admin_url or not app_url:
        pytest.skip("PostgreSQL RLS test requires migration and runtime database URLs.")

    user_a, user_b = uuid4(), uuid4()
    org_a, org_b = uuid4(), uuid4()
    workspace_a, workspace_b = uuid4(), uuid4()
    suffix = uuid4().hex
    email_a = f"a-{suffix}@example.test"
    email_b = f"b-{suffix}@example.test"
    admin_engine = create_async_engine(admin_url)
    app_engine = create_async_engine(app_url)

    try:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO users (id, email, display_name, password_hash) "
                    "VALUES (:id, :email, :name, 'test-hash')"
                ),
                [
                    {"id": user_a, "email": email_a, "name": "A"},
                    {"id": user_b, "email": email_b, "name": "B"},
                ],
            )
            await connection.execute(
                text(
                    "INSERT INTO organisations (id, kind, legal_name, slug) "
                    "VALUES (:id, 'company', :name, :slug)"
                ),
                [
                    {"id": org_a, "name": "Visible org", "slug": f"visible-{suffix}"},
                    {"id": org_b, "name": "Hidden org", "slug": f"hidden-{suffix}"},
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
                        "name": "Visible workspace",
                        "slug": f"visible-ws-{suffix}",
                    },
                    {
                        "id": workspace_b,
                        "org_id": org_b,
                        "name": "Hidden workspace",
                        "slug": f"hidden-ws-{suffix}",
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

        async with app_engine.connect() as connection:
            async with connection.begin():
                unscoped_users = (
                    await connection.execute(text("SELECT email FROM users"))
                ).scalars().all()
                assert unscoped_users == []

                auth_row = (
                    await connection.execute(
                        text(
                            "SELECT id, email FROM public.authenticate_user(:email)"
                        ),
                        {"email": email_a},
                    )
                ).mappings().one()
                assert auth_row["id"] == user_a
                assert auth_row["email"] == email_a

                await connection.execute(
                    text("SELECT set_config('app.user_id', :user_id, true)"),
                    {"user_id": str(user_a)},
                )
                visible_users = (
                    await connection.execute(text("SELECT email FROM users"))
                ).scalars().all()
                visible_orgs = (
                    await connection.execute(text("SELECT slug FROM organisations"))
                ).scalars().all()
                visible_workspaces = (
                    await connection.execute(text("SELECT slug FROM workspaces"))
                ).scalars().all()

        assert visible_users == [email_a]
        assert visible_orgs == [f"visible-{suffix}"]
        assert visible_workspaces == [f"visible-ws-{suffix}"]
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
        await app_engine.dispose()
