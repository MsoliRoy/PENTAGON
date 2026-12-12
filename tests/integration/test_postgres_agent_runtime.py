import json
import os
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from pentagon.api.app import create_app
from pentagon.core.database import engine as application_engine
from pentagon.core.security import hash_password
from pentagon.runtime.router import _sanitize_error_message


def test_worker_error_redaction_removes_credentials() -> None:
    message = (
        "Authorization: Bearer cloud-secret-value "
        "api_key=private-key-value ptw_abcd1234567890credential"
    )
    safe = _sanitize_error_message(message)
    assert "cloud-secret-value" not in safe
    assert "private-key-value" not in safe
    assert "ptw_abcd1234567890credential" not in safe
    assert "[REDACTED]" in safe


@pytest.mark.asyncio
async def test_agent_run_requires_approval_and_uses_scoped_worker_lease() -> None:
    admin_url = os.getenv("MIGRATION_DATABASE_URL")
    if not admin_url:
        pytest.skip("Requires PostgreSQL migration connection.")

    requester_id, approver_id = uuid4(), uuid4()
    org_id, workspace_id = uuid4(), uuid4()
    objective_id, agent_id, task_id = uuid4(), uuid4(), uuid4()
    suffix = uuid4().hex
    requester_email = f"runtime-requester-{suffix}@example.test"
    approver_email = f"runtime-approver-{suffix}@example.test"
    password = f"runtime-{suffix}-integration-password"
    admin_engine = create_async_engine(admin_url)

    try:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO users (id, email, display_name, password_hash, is_active) "
                    "VALUES (:id, :email, :name, :password_hash, true)"
                ),
                [
                    {
                        "id": requester_id,
                        "email": requester_email,
                        "name": "Runtime Requester",
                        "password_hash": hash_password(password),
                    },
                    {
                        "id": approver_id,
                        "email": approver_email,
                        "name": "Runtime Approver",
                        "password_hash": hash_password(password),
                    },
                ],
            )
            await connection.execute(
                text(
                    "INSERT INTO organisations (id, kind, legal_name, slug) "
                    "VALUES (:id, 'company', 'Runtime Test Org', :slug)"
                ),
                {"id": org_id, "slug": f"runtime-{suffix}"},
            )
            await connection.execute(
                text(
                    "INSERT INTO workspaces (id, organisation_id, name, slug) "
                    "VALUES (:id, :org_id, 'Runtime Workspace', :slug)"
                ),
                {"id": workspace_id, "org_id": org_id, "slug": f"runtime-workspace-{suffix}"},
            )
            await connection.execute(
                text(
                    "INSERT INTO organisation_memberships "
                    "(id, organisation_id, user_id, role_key, status) "
                    "VALUES (:id, :org_id, :user_id, :role, 'active')"
                ),
                [
                    {"id": uuid4(), "org_id": org_id, "user_id": requester_id, "role": "owner"},
                    {"id": uuid4(), "org_id": org_id, "user_id": approver_id, "role": "admin"},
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
                        "user_id": requester_id,
                        "role": "owner",
                    },
                    {
                        "id": uuid4(),
                        "workspace_id": workspace_id,
                        "user_id": approver_id,
                        "role": "admin",
                    },
                ],
            )
            await connection.execute(
                text(
                    "INSERT INTO objectives "
                    "(id, organisation_id, workspace_id, created_by, title, status, priority) "
                    "VALUES (:id, :org_id, :workspace_id, :created_by, 'Runtime Objective', 'active', 'normal')"
                ),
                {
                    "id": objective_id,
                    "org_id": org_id,
                    "workspace_id": workspace_id,
                    "created_by": requester_id,
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO agents "
                    "(id, organisation_id, workspace_id, created_by, agent_key, name, status, "
                    "execution_mode, capabilities, requested_tools, tool_grants) "
                    "VALUES (:id, :org_id, :workspace_id, :created_by, 'runtime-advisor', "
                    "'Runtime Advisor', 'active', 'advisory', "
                    "json_build_array('research'), '[]'::json, '[]'::json)"
                ),
                {
                    "id": agent_id,
                    "org_id": org_id,
                    "workspace_id": workspace_id,
                    "created_by": requester_id,
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO tasks "
                    "(id, organisation_id, workspace_id, objective_id, created_by, assigned_agent_id, "
                    "title, status, priority, position, dependencies) "
                    "VALUES (:id, :org_id, :workspace_id, :objective_id, :created_by, :agent_id, "
                    "'Prepare intelligence note', 'queued', 'normal', 0, '[]'::json)"
                ),
                {
                    "id": task_id,
                    "org_id": org_id,
                    "workspace_id": workspace_id,
                    "objective_id": objective_id,
                    "created_by": requester_id,
                    "agent_id": agent_id,
                },
            )

        async with AsyncClient(
            transport=ASGITransport(app=create_app()),
            base_url="http://pentagon.test",
        ) as client:
            requester_login = await client.post(
                "/api/v1/auth/token",
                json={"email": requester_email, "password": password},
            )
            approver_login = await client.post(
                "/api/v1/auth/token",
                json={"email": approver_email, "password": password},
            )
            assert requester_login.status_code == 200
            assert approver_login.status_code == 200
            scope = {
                "X-Organisation-ID": str(org_id),
                "X-Workspace-ID": str(workspace_id),
            }
            requester_headers = {
                **scope,
                "Authorization": f"Bearer {requester_login.json()['access_token']}",
            }
            approver_headers = {
                **scope,
                "Authorization": f"Bearer {approver_login.json()['access_token']}",
            }

            policy = await client.post(
                "/api/v1/policy/rules",
                headers=requester_headers,
                json={
                    "action_key": "agent.run.execute",
                    "effect": "require_approval",
                    "risk_level": "medium",
                    "required_approvals": 1,
                    "approver_roles": ["admin"],
                    "allow_requester_approval": False,
                    "approval_ttl_minutes": 60,
                },
            )
            assert policy.status_code == 201

            credential_response = await client.post(
                "/api/v1/runtime/workers",
                headers=requester_headers,
                json={"name": "CI isolated worker"},
            )
            assert credential_response.status_code == 201
            worker_token = credential_response.json()["token"]
            worker_headers = {"X-Pentagon-Worker-Token": worker_token}

            run_payload = {
                "task_id": str(task_id),
                "agent_id": str(agent_id),
                "idempotency_key": f"ci-run-{suffix}",
                "input_payload": {"objective": "Prepare a concise intelligence note."},
            }
            non_json_run_payload = {
                "task_id": str(task_id),
                "agent_id": str(agent_id),
                "idempotency_key": f"ci-nan-{suffix}",
                "input_payload": {"score": float("nan")},
            }
            non_json_run = await client.post(
                "/api/v1/runtime/runs",
                headers={**requester_headers, "Content-Type": "application/json"},
                content=json.dumps(non_json_run_payload, allow_nan=True),
            )
            assert non_json_run.status_code == 422

            run_response = await client.post(
                "/api/v1/runtime/runs",
                headers=requester_headers,
                json=run_payload,
            )
            assert run_response.status_code == 201
            run = run_response.json()
            assert run["status"] == "awaiting_approval"
            assert run["approval_request_id"]

            replay = await client.post(
                "/api/v1/runtime/runs",
                headers=requester_headers,
                json=run_payload,
            )
            assert replay.status_code == 201
            assert replay.json()["id"] == run["id"]

            conflicting_replay = await client.post(
                "/api/v1/runtime/runs",
                headers=requester_headers,
                json={**run_payload, "input_payload": {"objective": "Changed payload."}},
            )
            assert conflicting_replay.status_code == 409

            premature_claim = await client.post(
                "/api/v1/runtime/claim",
                headers=worker_headers,
                json={"worker_instance_id": "ci-worker-01", "lease_seconds": 60},
            )
            assert premature_claim.status_code == 200
            assert premature_claim.json()["run"] is None

            approval = await client.post(
                f"/api/v1/approvals/{run['approval_request_id']}/decisions",
                headers=approver_headers,
                json={"decision": "approved", "comment": "Authorised for controlled advisory processing."},
            )
            assert approval.status_code == 200
            assert approval.json()["status"] == "approved"

            queued = await client.get(
                f"/api/v1/runtime/runs/{run['id']}",
                headers=requester_headers,
            )
            assert queued.status_code == 200
            assert queued.json()["status"] == "queued"

            claim = await client.post(
                "/api/v1/runtime/claim",
                headers=worker_headers,
                json={"worker_instance_id": "ci-worker-01", "lease_seconds": 60},
            )
            assert claim.status_code == 200
            claimed = claim.json()["run"]
            assert claimed["id"] == run["id"]
            assert claimed["tool_grants"] == []
            lease = {
                "worker_instance_id": "ci-worker-01",
                "lease_token": claimed["lease_token"],
            }

            second_claim = await client.post(
                "/api/v1/runtime/claim",
                headers=worker_headers,
                json={"worker_instance_id": "ci-worker-02", "lease_seconds": 60},
            )
            assert second_claim.status_code == 200
            assert second_claim.json()["run"] is None

            wrong_instance = await client.post(
                f"/api/v1/runtime/runs/{run['id']}/start",
                headers=worker_headers,
                json={"worker_instance_id": "different-worker", "lease_token": lease["lease_token"]},
            )
            assert wrong_instance.status_code == 409

            started = await client.post(
                f"/api/v1/runtime/runs/{run['id']}/start",
                headers=worker_headers,
                json=lease,
            )
            assert started.status_code == 200
            assert started.json()["status"] == "running"

            heartbeat = await client.post(
                f"/api/v1/runtime/runs/{run['id']}/heartbeat",
                headers=worker_headers,
                json=lease,
            )
            assert heartbeat.status_code == 200
            assert heartbeat.json()["cancel_requested"] is False

            rejected_secret_output = await client.post(
                f"/api/v1/runtime/runs/{run['id']}/complete",
                headers=worker_headers,
                json={**lease, "output_payload": {"access_token": "must-not-persist"}},
            )
            assert rejected_secret_output.status_code == 422

            accepted_usage_output = await client.post(
                f"/api/v1/runtime/runs/{run['id']}/complete",
                headers=worker_headers,
                json={
                    **lease,
                    "output_payload": {
                        "provider": "ollama",
                        "model": "qwen2.5:0.5b",
                        "usage": {"prompt_tokens": 18, "completion_tokens": 31},
                        "latency_ms": 850,
                    },
                },
            )
            assert accepted_usage_output.status_code == 200

            completed = await client.post(
                f"/api/v1/runtime/runs/{run['id']}/complete",
                headers=worker_headers,
                json={**lease, "output_payload": {"summary": "Advisory run completed.", "provider": "ollama", "model": "qwen2.5:0.5b", "usage": {"prompt_tokens": 18, "completion_tokens": 31}, "latency_ms": 850}},
            )
            assert completed.status_code == 200
            assert completed.json()["status"] == "succeeded"

            usage_events = await client.get(
                "/api/v1/runtime/usage",
                headers=requester_headers,
            )
            assert usage_events.status_code == 200
            usage_record = next(item for item in usage_events.json() if item["run_id"] == run["id"])
            assert usage_record["prompt_tokens"] == 18
            assert usage_record["completion_tokens"] == 31
            assert usage_record["provider"] == "ollama"

            run_events = await client.get(
                f"/api/v1/runtime/runs/{run['id']}/events",
                headers=requester_headers,
            )
            assert run_events.status_code == 200
            assert {event["event_type"] for event in run_events.json()} >= {
                "agent_run.requested",
                "agent_run.approved_and_queued",
                "agent_run.claimed",
                "agent_run.started",
                "agent_run.heartbeat",
                "agent_run.succeeded",
            }

            still_queued_task = await connectionless_task_status(client, task_id, requester_headers)
            assert still_queued_task == "queued"

            second_run = await client.post(
                "/api/v1/runtime/runs",
                headers=requester_headers,
                json={
                    **run_payload,
                    "idempotency_key": f"ci-cancel-{suffix}",
                },
            )
            assert second_run.status_code == 201
            assert second_run.json()["status"] == "awaiting_approval"
            cancelled_run = await client.post(
                f"/api/v1/runtime/runs/{second_run.json()['id']}/cancel",
                headers=requester_headers,
            )
            assert cancelled_run.status_code == 200
            assert cancelled_run.json()["status"] == "cancelled"
            cancelled_approval = await client.get(
                f"/api/v1/approvals/{second_run.json()['approval_request_id']}",
                headers=requester_headers,
            )
            assert cancelled_approval.status_code == 200
            assert cancelled_approval.json()["status"] == "cancelled"

            expiring_run = await client.post(
                "/api/v1/runtime/runs",
                headers=requester_headers,
                json={
                    **run_payload,
                    "idempotency_key": f"ci-expire-{suffix}",
                },
            )
            assert expiring_run.status_code == 201
            async with admin_engine.begin() as connection:
                await connection.execute(
                    text(
                        "UPDATE approval_requests SET expires_at = now() - interval '1 minute' "
                        "WHERE id = :id"
                    ),
                    {"id": expiring_run.json()["approval_request_id"]},
                )
            expired_approval = await client.get(
                f"/api/v1/approvals/{expiring_run.json()['approval_request_id']}",
                headers=requester_headers,
            )
            assert expired_approval.status_code == 200
            assert expired_approval.json()["status"] == "expired"
            expired_run = await client.get(
                f"/api/v1/runtime/runs/{expiring_run.json()['id']}",
                headers=requester_headers,
            )
            assert expired_run.status_code == 200
            assert expired_run.json()["status"] == "cancelled"

            revoke = await client.patch(
                f"/api/v1/runtime/workers/{credential_response.json()['id']}",
                headers=requester_headers,
                json={"is_active": False},
            )
            assert revoke.status_code == 200
            revoked_claim = await client.post(
                "/api/v1/runtime/claim",
                headers=worker_headers,
                json={"worker_instance_id": "ci-worker-03", "lease_seconds": 60},
            )
            assert revoked_claim.status_code == 401

    finally:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM agent_run_events WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM agent_runs WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM worker_credentials WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM approval_decisions WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM approval_requests WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM policy_rules WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM audit_events WHERE workspace_id = :workspace_id"),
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
                text("DELETE FROM workspace_memberships WHERE user_id IN (:a, :b)"),
                {"a": requester_id, "b": approver_id},
            )
            await connection.execute(
                text("DELETE FROM organisation_memberships WHERE user_id IN (:a, :b)"),
                {"a": requester_id, "b": approver_id},
            )
            await connection.execute(
                text("DELETE FROM workspaces WHERE id = :id"),
                {"id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM organisations WHERE id = :id"),
                {"id": org_id},
            )
            await connection.execute(
                text("DELETE FROM users WHERE id IN (:a, :b)"),
                {"a": requester_id, "b": approver_id},
            )
        await admin_engine.dispose()
        await application_engine.dispose()


async def connectionless_task_status(
    client: AsyncClient,
    task_id,
    headers: dict[str, str],
) -> str:
    response = await client.get("/api/v1/tasks", headers=headers)
    assert response.status_code == 200
    task = next(item for item in response.json() if item["id"] == str(task_id))
    return task["status"]
