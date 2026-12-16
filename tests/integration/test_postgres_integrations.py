"""End-to-end PostgreSQL tests for the governed integration registry HTTP API.

The register endpoint previously committed the transaction and then refreshed the
newly inserted row; under forced row-level security the tenant context is
transaction-scoped, so the post-commit refresh failed. This suite pins the
register/read/idempotency behaviour over the real RLS path.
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


@pytest.mark.asyncio
async def test_integration_registration_is_tenant_scoped_and_idempotent() -> None:
    admin_url = os.getenv("MIGRATION_DATABASE_URL")
    if not admin_url:
        pytest.skip("Requires PostgreSQL migration connection.")

    owner_id, viewer_id = uuid4(), uuid4()
    org_id, workspace_id = uuid4(), uuid4()
    suffix = uuid4().hex
    owner_email = f"owner-{suffix}@example.test"
    viewer_email = f"viewer-{suffix}@example.test"
    password = f"pentagon-{suffix}-integration-password"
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
                    {"id": owner_id, "email": owner_email, "name": "Workspace Owner", "password_hash": hash_password(password)},
                    {"id": viewer_id, "email": viewer_email, "name": "Workspace Viewer", "password_hash": hash_password(password)},
                ],
            )
            await connection.execute(
                text(
                    "INSERT INTO organisations (id, kind, legal_name, slug) "
                    "VALUES (:id, 'company', :name, :slug)"
                ),
                {"id": org_id, "name": "Integration Test Org", "slug": f"integration-{suffix}"},
            )
            await connection.execute(
                text(
                    "INSERT INTO workspaces (id, organisation_id, name, slug) "
                    "VALUES (:id, :org_id, 'Test Workspace', :slug)"
                ),
                {"id": workspace_id, "org_id": org_id, "slug": f"workspace-{suffix}"},
            )
            await connection.execute(
                text(
                    "INSERT INTO organisation_memberships "
                    "(id, organisation_id, user_id, role_key, status) "
                    "VALUES (:id, :org_id, :user_id, :role, 'active')"
                ),
                [
                    {"id": uuid4(), "org_id": org_id, "user_id": owner_id, "role": "owner"},
                    {"id": uuid4(), "org_id": org_id, "user_id": viewer_id, "role": "viewer"},
                ],
            )
            await connection.execute(
                text(
                    "INSERT INTO workspace_memberships "
                    "(id, workspace_id, user_id, role_key, status) "
                    "VALUES (:id, :workspace_id, :user_id, :role, 'active')"
                ),
                [
                    {"id": uuid4(), "workspace_id": workspace_id, "user_id": owner_id, "role": "owner"},
                    {"id": uuid4(), "workspace_id": workspace_id, "user_id": viewer_id, "role": "viewer"},
                ],
            )

        async with AsyncClient(
            transport=ASGITransport(app=app), base_url="http://pentagon.test"
        ) as client:
            owner_login = await client.post(
                "/api/v1/auth/token",
                json={"email": owner_email, "password": password},
            )
            assert owner_login.status_code == 200
            owner_headers = {
                "Authorization": f"Bearer {owner_login.json()['access_token']}",
                "X-Organisation-ID": str(org_id),
                "X-Workspace-ID": str(workspace_id),
            }

            # Register a planned integration (owner has integration.manage).
            registered = await client.post(
                "/api/v1/integrations",
                headers=owner_headers,
                json={"system_key": "github"},
            )
            assert registered.status_code == 201, registered.text
            body = registered.json()
            assert body["system_key"] == "github"
            assert body["status"] == "planned"
            assert body["id"]

            # Duplicate registration for the same workspace is rejected.
            duplicate = await client.post(
                "/api/v1/integrations",
                headers=owner_headers,
                json={"system_key": "github"},
            )
            assert duplicate.status_code == 409

            # The catalog reflects the planned registration.
            catalog = await client.get("/api/v1/integrations", headers=owner_headers)
            assert catalog.status_code == 200
            github = next(item for item in catalog.json() if item["system_key"] == "github")
            assert github["registered"] is True
            assert github["registration_status"] == "planned"

            # The registration is audited with attribution and correlation.
            audit = await client.get(
                "/api/v1/audit/events",
                headers=owner_headers,
                params={"resource_type": "integration_connection"},
            )
            assert audit.status_code == 200
            planned = [e for e in audit.json() if e["event_type"] == "integration.planned"]
            assert planned
            assert planned[0]["actor_display_name"] == "Workspace Owner"
            assert planned[0]["correlation_id"]

            # A viewer can read the catalogue but cannot register.
            viewer_login = await client.post(
                "/api/v1/auth/token",
                json={"email": viewer_email, "password": password},
            )
            assert viewer_login.status_code == 200
            viewer_headers = {
                "Authorization": f"Bearer {viewer_login.json()['access_token']}",
                "X-Organisation-ID": str(org_id),
                "X-Workspace-ID": str(workspace_id),
            }
            viewer_catalog = await client.get("/api/v1/integrations", headers=viewer_headers)
            assert viewer_catalog.status_code == 200
            denied = await client.post(
                "/api/v1/integrations",
                headers=viewer_headers,
                json={"system_key": "oxcart"},
            )
            assert denied.status_code == 403

    finally:
        await admin_engine.dispose()
        await application_engine.dispose()
