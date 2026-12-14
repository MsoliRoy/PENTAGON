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
async def test_workspace_policy_and_approval_workflow() -> None:
    admin_url = os.getenv("MIGRATION_DATABASE_URL")
    if not admin_url:
        pytest.skip("Requires PostgreSQL migration connection.")
    requester_id, approver_id = uuid4(), uuid4()
    org_id, workspace_id = uuid4(), uuid4()
    suffix = uuid4().hex
    requester_email = f"requester-{suffix}@example.test"
    approver_email = f"approver-{suffix}@example.test"
    password = f"policy-{suffix}-integration-password"
    admin_engine = create_async_engine(admin_url)
    try:
        async with admin_engine.begin() as connection:
            await connection.execute(text(
                "INSERT INTO users (id, email, display_name, password_hash, is_active) "
                "VALUES (:id, :email, :name, :password_hash, true)"
            ), [
                {"id": requester_id, "email": requester_email, "name": "Policy Requester", "password_hash": hash_password(password)},
                {"id": approver_id, "email": approver_email, "name": "Policy Approver", "password_hash": hash_password(password)},
            ])
            await connection.execute(text(
                "INSERT INTO organisations (id, kind, legal_name, slug) VALUES (:id, 'company', 'Policy Test Org', :slug)"
            ), {"id": org_id, "slug": f"policy-{suffix}"})
            await connection.execute(text(
                "INSERT INTO workspaces (id, organisation_id, name, slug) VALUES (:id, :org_id, 'Policy Workspace', :slug)"
            ), {"id": workspace_id, "org_id": org_id, "slug": f"policy-workspace-{suffix}"})
            await connection.execute(text(
                "INSERT INTO organisation_memberships (id, organisation_id, user_id, role_key, status) "
                "VALUES (:id, :org_id, :user_id, :role, 'active')"
            ), [
                {"id": uuid4(), "org_id": org_id, "user_id": requester_id, "role": "owner"},
                {"id": uuid4(), "org_id": org_id, "user_id": approver_id, "role": "admin"},
            ])
            await connection.execute(text(
                "INSERT INTO workspace_memberships (id, workspace_id, user_id, role_key, status) "
                "VALUES (:id, :workspace_id, :user_id, :role, 'active')"
            ), [
                {"id": uuid4(), "workspace_id": workspace_id, "user_id": requester_id, "role": "owner"},
                {"id": uuid4(), "workspace_id": workspace_id, "user_id": approver_id, "role": "admin"},
            ])
        async with AsyncClient(transport=ASGITransport(app=create_app()), base_url="http://pentagon.test") as client:
            requester_login = await client.post("/api/v1/auth/token", json={"email": requester_email, "password": password})
            approver_login = await client.post("/api/v1/auth/token", json={"email": approver_email, "password": password})
            assert requester_login.status_code == 200
            assert approver_login.status_code == 200
            scope = {"X-Organisation-ID": str(org_id), "X-Workspace-ID": str(workspace_id)}
            requester_headers = {**scope, "Authorization": f"Bearer {requester_login.json()['access_token']}"}
            approver_headers = {**scope, "Authorization": f"Bearer {approver_login.json()['access_token']}"}

            approval_data = {
                "action_key": "external.message.send",
                "resource_type": "message",
                "title": "Send client communication",
                "reason": "The client has reviewed and approved the draft.",
                "payload": {"recipient_ref": "client-001", "template_ref": "notice-v1"},
            }
            no_policy = await client.post("/api/v1/approvals", headers=requester_headers, json=approval_data)
            assert no_policy.status_code == 403

            invalid_high_rule = await client.post(
                "/api/v1/policy/rules",
                headers=requester_headers,
                json={
                    "action_key": "external.payment.release",
                    "risk_level": "critical",
                    "required_approvals": 1,
                    "approver_roles": ["owner", "admin"],
                },
            )
            assert invalid_high_rule.status_code == 422

            rule = await client.post("/api/v1/policy/rules", headers=requester_headers, json={
                "action_key": "external.message.send",
                "effect": "require_approval",
                "risk_level": "medium",
                "required_approvals": 1,
                "approver_roles": ["admin"],
                "allow_requester_approval": False,
                "approval_ttl_minutes": 60,
            })
            assert rule.status_code == 201

            submitted = await client.post("/api/v1/approvals", headers=requester_headers, json=approval_data)
            assert submitted.status_code == 201
            approval = submitted.json()
            assert approval["status"] == "pending"
            assert len(approval["payload_hash"]) == 64

            changed_rule = await client.patch(
                f"/api/v1/policy/rules/{rule.json()['id']}",
                headers=requester_headers,
                json={"approver_roles": ["owner"]},
            )
            assert changed_rule.status_code == 200

            self_decision = await client.post(
                f"/api/v1/approvals/{approval['id']}/decisions",
                headers=requester_headers,
                json={"decision": "approved", "comment": "Self approval must be blocked."},
            )
            assert self_decision.status_code == 403

            decision = await client.post(
                f"/api/v1/approvals/{approval['id']}/decisions",
                headers=approver_headers,
                json={"decision": "approved", "comment": "Reviewed and authorised."},
            )
            assert decision.status_code == 200
            assert decision.json()["status"] == "approved"
            assert len(decision.json()["decisions"]) == 1
            audit = await client.get("/api/v1/audit/events", params={"resource_type": "approval_request"}, headers=requester_headers)
            assert audit.status_code == 200
            assert {event["event_type"] for event in audit.json()} >= {"approval.requested", "approval.approved"}

            deny_rule = await client.post(
                "/api/v1/policy/rules",
                headers=requester_headers,
                json={
                    "action_key": "external.file.delete",
                    "effect": "deny",
                    "risk_level": "critical",
                    "required_approvals": 2,
                    "approver_roles": ["owner", "admin"],
                },
            )
            assert deny_rule.status_code == 201
            denied_request = await client.post(
                "/api/v1/approvals",
                headers=requester_headers,
                json={
                    "action_key": "external.file.delete",
                    "resource_type": "file",
                    "title": "Delete a protected file",
                    "reason": "This action should be blocked by the explicit policy.",
                    "payload": {"file_ref": "protected-002"},
                },
            )
            assert denied_request.status_code == 403

            cancellation = await client.post(
                "/api/v1/approvals",
                headers=requester_headers,
                json={
                    "action_key": "external.message.send",
                    "resource_type": "message",
                    "title": "Cancel a communication request",
                    "reason": "The request is no longer needed by the business.",
                    "payload": {"recipient_ref": "client-002"},
                },
            )
            assert cancellation.status_code == 201
            cancelled = await client.post(
                f"/api/v1/approvals/{cancellation.json()['id']}/cancel",
                headers=requester_headers,
            )
            assert cancelled.status_code == 200
            assert cancelled.json()["status"] == "cancelled"
    finally:
        async with admin_engine.begin() as connection:
            await connection.execute(text("DELETE FROM approval_decisions WHERE workspace_id = :workspace_id"), {"workspace_id": workspace_id})
            await connection.execute(text("DELETE FROM approval_requests WHERE workspace_id = :workspace_id"), {"workspace_id": workspace_id})
            await connection.execute(text("DELETE FROM policy_rules WHERE workspace_id = :workspace_id"), {"workspace_id": workspace_id})
            await connection.execute(text("DELETE FROM audit_events WHERE workspace_id = :workspace_id"), {"workspace_id": workspace_id})
            await connection.execute(text("DELETE FROM workspace_memberships WHERE user_id IN (:a, :b)"), {"a": requester_id, "b": approver_id})
            await connection.execute(text("DELETE FROM organisation_memberships WHERE user_id IN (:a, :b)"), {"a": requester_id, "b": approver_id})
            await connection.execute(text("DELETE FROM workspaces WHERE id = :id"), {"id": workspace_id})
            await connection.execute(text("DELETE FROM organisations WHERE id = :id"), {"id": org_id})
            await connection.execute(text("DELETE FROM users WHERE id IN (:a, :b)"), {"a": requester_id, "b": approver_id})
        await admin_engine.dispose()
        await application_engine.dispose()
