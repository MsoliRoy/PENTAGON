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
async def test_postgres_objective_task_agent_and_audit_api(monkeypatch: pytest.MonkeyPatch) -> None:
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
                        "id": owner_id,
                        "email": owner_email,
                        "name": "Workspace Owner",
                        "password_hash": hash_password(password),
                    },
                    {
                        "id": viewer_id,
                        "email": viewer_email,
                        "name": "Workspace Viewer",
                        "password_hash": hash_password(password),
                    },
                ],
            )
            await connection.execute(
                text(
                    "INSERT INTO organisations (id, kind, legal_name, slug) "
                    "VALUES (:id, 'company', :name, :slug)"
                ),
                {
                    "id": org_id,
                    "name": "Work API Test Org",
                    "slug": f"work-api-{suffix}",
                },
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
                    {
                        "id": uuid4(),
                        "workspace_id": workspace_id,
                        "user_id": owner_id,
                        "role": "owner",
                    },
                    {
                        "id": uuid4(),
                        "workspace_id": workspace_id,
                        "user_id": viewer_id,
                        "role": "viewer",
                    },
                ],
            )

        async with AsyncClient(
            transport=ASGITransport(app=create_app()),
            base_url="http://pentagon.test",
        ) as client:
            login = await client.post(
                "/api/v1/auth/token",
                json={"email": owner_email, "password": password},
            )
            assert login.status_code == 200
            owner_headers = {
                "Authorization": f"Bearer {login.json()['access_token']}",
                "X-Organisation-ID": str(org_id),
                "X-Workspace-ID": str(workspace_id),
            }

            agent_response = await client.post(
                "/api/v1/agents",
                headers=owner_headers,
                json={
                    "agent_key": "research-analyst",
                    "name": "Research Analyst",
                    "description": "Advisory-only research specialist.",
                    "capabilities": ["research", "synthesis"],
                    "requested_tools": ["github.read"],
                },
            )
            assert agent_response.status_code == 201
            agent = agent_response.json()
            assert agent["status"] == "draft"
            assert agent["execution_mode"] == "advisory"
            assert agent["requested_tools"] == ["github.read"]
            assert agent["tool_grants"] == []

            activate_agent = await client.patch(
                f"/api/v1/agents/{agent['id']}",
                headers=owner_headers,
                json={"status": "active"},
            )
            assert activate_agent.status_code == 200
            assert activate_agent.json()["tool_grants"] == []

            objective_response = await client.post(
                "/api/v1/objectives",
                headers=owner_headers,
                json={
                    "title": "Establish executive research workflow",
                    "description": "Create a governed research and synthesis process.",
                    "priority": "high",
                },
            )
            assert objective_response.status_code == 201
            objective = objective_response.json()
            assert objective["status"] == "draft"
            assert objective["workspace_id"] == str(workspace_id)

            task_response = await client.post(
                f"/api/v1/objectives/{objective['id']}/tasks",
                headers=owner_headers,
                json={
                    "title": "Prepare research brief",
                    "priority": "normal",
                    "assigned_agent_id": agent["id"],
                },
            )
            assert task_response.status_code == 201
            task = task_response.json()
            assert task["status"] == "planned"
            assert task["assigned_agent_id"] == agent["id"]
            assert task["assigned_user_id"] is None

            update_task = await client.patch(
                f"/api/v1/tasks/{task['id']}",
                headers={**owner_headers, "X-Correlation-ID": "corr-task-update"},
                json={"status": "queued"},
            )
            assert update_task.status_code == 200
            assert update_task.json()["status"] == "queued"

            objective_list = await client.get("/api/v1/objectives", headers=owner_headers)
            assert objective_list.status_code == 200
            assert [item["id"] for item in objective_list.json()] == [objective["id"]]

            agent_list = await client.get("/api/v1/agents", headers=owner_headers)
            assert agent_list.status_code == 200
            assert [item["id"] for item in agent_list.json()] == [agent["id"]]

            audit = await client.get(
                "/api/v1/audit/events",
                params={"resource_type": "task"},
                headers=owner_headers,
            )
            assert audit.status_code == 200
            assert len(audit.json()) == 2
            assert {event["event_type"] for event in audit.json()} == {
                "task.created",
                "task.updated",
            }
            task_events = {event["event_type"]: event for event in audit.json()}
            assert task_events["task.updated"]["correlation_id"] == "corr-task-update"
            assert task_events["task.created"]["correlation_id"]
            assert task_events["task.created"]["actor_display_name"] == "Workspace Owner"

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
            denied_objective = await client.post(
                "/api/v1/objectives",
                headers=viewer_headers,
                json={"title": "Unauthorised objective"},
            )
            assert denied_objective.status_code == 403

            denied_agent = await client.post(
                "/api/v1/agents",
                headers=viewer_headers,
                json={
                    "agent_key": "forbidden-agent",
                    "name": "Forbidden Agent",
                    "capabilities": ["research"],
                },
            )
            assert denied_agent.status_code == 403
            integration_response = await client.post(
                "/api/v1/integrations",
                headers=owner_headers,
                json={
                    "name": "GitHub read-only",
                    "provider_key": "github-readonly",
                    "category": "source_control",
                    "service_identity": "svc:pentagon-github-readonly",
                    "secret_reference": "vault://integrations/github-readonly",
                    "notes": "Scoped read-only repository metadata boundary.",
                },
            )
            assert integration_response.status_code == 201
            integration = integration_response.json()
            assert integration["status"] == "draft"
            assert integration["secret_reference"] == "vault://integrations/github-readonly"
            activate_integration = await client.patch(
                f"/api/v1/integrations/{integration['id']}",
                headers=owner_headers,
                json={"status": "active"},
            )
            assert activate_integration.status_code == 200
            assert activate_integration.json()["status"] == "active"

            incomplete_integration = await client.post(
                "/api/v1/integrations",
                headers=owner_headers,
                json={
                    "name": "OXCART incomplete boundary",
                    "provider_key": "oxcart-readonly",
                    "category": "engineering",
                    "service_identity": "svc:pentagon-oxcart-readonly",
                },
            )
            assert incomplete_integration.status_code == 201
            denied_activation = await client.patch(
                f"/api/v1/integrations/{incomplete_integration.json()['id']}",
                headers=owner_headers,
                json={"status": "active"},
            )
            assert denied_activation.status_code == 409
            denied_unregistered_oxcart_read = await client.get(
                "/api/v1/integrations/oxcart/evidence",
                headers=owner_headers,
            )
            assert denied_unregistered_oxcart_read.status_code == 404
            denied_viewer_provider_status = await client.get(
                "/api/v1/integrations/github/status",
                headers=viewer_headers,
            )
            assert denied_viewer_provider_status.status_code == 403

            bad_activation = await client.patch(
                f"/api/v1/integrations/{integration['id']}",
                headers=owner_headers,
                json={"service_identity": ""},
            )
            assert bad_activation.status_code == 409
            viewer_integrations = await client.get("/api/v1/integrations", headers=viewer_headers)
            assert viewer_integrations.status_code == 200
            assert {item["id"] for item in viewer_integrations.json()} == {
                integration["id"],
                incomplete_integration.json()["id"],
            }
            denied_integration = await client.post(
                "/api/v1/integrations",
                headers=viewer_headers,
                json={
                    "name": "Forbidden integration",
                    "provider_key": "forbidden-integration",
                },
            )
            assert denied_integration.status_code == 403

            from pentagon.core.config import settings

            monkeypatch.setattr(settings, "require_mfa_for_sensitive_actions", True)
            owner_provider_status = await client.get(
                "/api/v1/integrations/github/status",
                headers=owner_headers,
            )
            assert owner_provider_status.status_code == 403
            step_up_denied_deactivation = await client.patch(
                f"/api/v1/integrations/{integration['id']}",
                headers=owner_headers,
                json={"status": "disabled"},
            )
            assert step_up_denied_deactivation.status_code == 403

    finally:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM audit_events WHERE actor_user_id IN (:owner, :viewer)"),
                {"owner": owner_id, "viewer": viewer_id},
            )
            await connection.execute(
                text("DELETE FROM integration_records WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM tasks WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM agents WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM objectives WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM workspace_memberships WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM organisation_memberships WHERE organisation_id = :org_id"),
                {"org_id": org_id},
            )
            await connection.execute(
                text("DELETE FROM workspaces WHERE id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM organisations WHERE id = :org_id"),
                {"org_id": org_id},
            )
            await connection.execute(
                text("DELETE FROM users WHERE id IN (:owner, :viewer)"),
                {"owner": owner_id, "viewer": viewer_id},
            )
        await admin_engine.dispose()
        await application_engine.dispose()
