"""PostgreSQL acceptance of the governed advisory run lifecycle.

The test drives policy creation, run request, owner approval, worker credential
issuance, lease claim/start/heartbeat/completion, telemetry and token settlement
through the real API. It also proves that a rejected request is never claimable.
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


def _headers(token: str, organisation_id, workspace_id) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "X-Organisation-ID": str(organisation_id),
        "X-Workspace-ID": str(workspace_id),
    }


@pytest.mark.asyncio
async def test_postgres_policy_approval_worker_lease_and_token_settlement() -> None:
    admin_url = os.getenv("MIGRATION_DATABASE_URL")
    if not admin_url:
        pytest.skip("Governed runtime acceptance requires MIGRATION_DATABASE_URL.")

    owner_id, requester_id = uuid4(), uuid4()
    organisation_id, workspace_id = uuid4(), uuid4()
    suffix = uuid4().hex
    owner_email = f"run-owner-{suffix}@example.test"
    requester_email = f"run-requester-{suffix}@example.test"
    password = f"governed-run-{suffix}-StrongPassword"
    admin_engine = create_async_engine(admin_url)

    try:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO users "
                    "(id, email, display_name, password_hash, is_active, is_platform_admin) "
                    "VALUES (:owner_id, :owner_email, 'Run Owner', :password_hash, true, false), "
                    "(:requester_id, :requester_email, 'Run Requester', :password_hash, true, false)"
                ),
                {
                    "owner_id": owner_id,
                    "owner_email": owner_email,
                    "requester_id": requester_id,
                    "requester_email": requester_email,
                    "password_hash": hash_password(password),
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO organisations (id, kind, legal_name, slug, status) "
                    "VALUES (:id, 'company', 'Governed Run Org', :slug, 'active')"
                ),
                {"id": organisation_id, "slug": f"governed-run-{suffix}"},
            )
            await connection.execute(
                text(
                    "INSERT INTO workspaces (id, organisation_id, name, slug, status) "
                    "VALUES (:id, :org, 'Governed Run Workspace', :slug, 'active')"
                ),
                {
                    "id": workspace_id,
                    "org": organisation_id,
                    "slug": f"governed-run-workspace-{suffix}",
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO organisation_memberships "
                    "(id, organisation_id, user_id, role_key, status) VALUES "
                    "(:owner_membership, :org, :owner, 'member', 'active'), "
                    "(:requester_membership, :org, :requester, 'member', 'active')"
                ),
                {
                    "owner_membership": uuid4(),
                    "requester_membership": uuid4(),
                    "org": organisation_id,
                    "owner": owner_id,
                    "requester": requester_id,
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO workspace_memberships "
                    "(id, workspace_id, user_id, role_key, status) VALUES "
                    "(:owner_membership, :workspace, :owner, 'owner', 'active'), "
                    "(:requester_membership, :workspace, :requester, 'member', 'active')"
                ),
                {
                    "owner_membership": uuid4(),
                    "requester_membership": uuid4(),
                    "workspace": workspace_id,
                    "owner": owner_id,
                    "requester": requester_id,
                },
            )

        async with AsyncClient(
            transport=ASGITransport(app=create_app()),
            base_url="https://pentagon.test",
        ) as client:
            owner_login = await client.post(
                "/api/v1/auth/token",
                json={"email": owner_email, "password": password},
            )
            requester_login = await client.post(
                "/api/v1/auth/token",
                json={"email": requester_email, "password": password},
            )
            assert owner_login.status_code == 200
            assert requester_login.status_code == 200
            owner_headers = _headers(
                owner_login.json()["access_token"], organisation_id, workspace_id
            )
            requester_headers = _headers(
                requester_login.json()["access_token"], organisation_id, workspace_id
            )

            policy_response = await client.post(
                "/api/v1/policy/rules",
                headers=owner_headers,
                json={
                    "action_key": "agent.run.execute",
                    "effect": "require_approval",
                    "risk_level": "medium",
                    "required_approvals": 1,
                    "approver_roles": ["owner", "admin"],
                    "allow_requester_approval": False,
                    "approval_ttl_minutes": 60,
                },
            )
            assert policy_response.status_code == 201, policy_response.text
            policy = policy_response.json()
            assert policy["enabled"] is True
            assert policy["effect"] == "require_approval"

            objective_response = await client.post(
                "/api/v1/objectives",
                headers=owner_headers,
                json={"title": "Execute governed advisory research", "priority": "high"},
            )
            assert objective_response.status_code == 201, objective_response.text
            objective_id = objective_response.json()["id"]
            activated_objective = await client.patch(
                f"/api/v1/objectives/{objective_id}",
                headers=owner_headers,
                json={"status": "active"},
            )
            assert activated_objective.status_code == 200
            assert activated_objective.json()["status"] == "active"

            agent_response = await client.post(
                "/api/v1/agents",
                headers=owner_headers,
                json={
                    "agent_key": f"advisory-{suffix[:12]}",
                    "name": "Governed Advisory Agent",
                    "capabilities": ["research", "synthesis"],
                    "requested_tools": [],
                },
            )
            assert agent_response.status_code == 201, agent_response.text
            agent_id = agent_response.json()["id"]
            assert agent_response.json()["tool_grants"] == []
            activated_agent = await client.patch(
                f"/api/v1/agents/{agent_id}",
                headers=owner_headers,
                json={"status": "active"},
            )
            assert activated_agent.status_code == 200
            assert activated_agent.json()["status"] == "active"
            assert activated_agent.json()["tool_grants"] == []

            task_response = await client.post(
                f"/api/v1/objectives/{objective_id}/tasks",
                headers=owner_headers,
                json={
                    "title": "Run the approved research task",
                    "priority": "normal",
                    "assigned_agent_id": agent_id,
                },
            )
            assert task_response.status_code == 201, task_response.text
            task_id = task_response.json()["id"]

            run_payload = {
                "task_id": task_id,
                "agent_id": agent_id,
                "idempotency_key": f"run-{suffix}-approved",
                "input_payload": {"brief": "Synthetic acceptance workload."},
            }
            requester_cannot_manage_policy = await client.post(
                "/api/v1/policy/rules",
                headers=requester_headers,
                json={
                    "action_key": "agent.run.execute",
                    "effect": "deny",
                    "risk_level": "medium",
                    "required_approvals": 1,
                    "approver_roles": ["owner"],
                },
            )
            assert requester_cannot_manage_policy.status_code == 403

            run_response = await client.post(
                "/api/v1/runtime/runs",
                headers=requester_headers,
                json=run_payload,
            )
            assert run_response.status_code == 201, run_response.text
            run = run_response.json()
            run_id = run["id"]
            approval_id = run["approval_request_id"]
            assert approval_id
            assert run["status"] == "awaiting_approval"
            assert run["attempt_count"] == 0

            approval_detail = await client.get(
                f"/api/v1/approvals/{approval_id}",
                headers=owner_headers,
            )
            assert approval_detail.status_code == 200
            assert approval_detail.json()["status"] == "pending"
            assert approval_detail.json()["action_key"] == "agent.run.execute"

            requester_decision = await client.post(
                f"/api/v1/approvals/{approval_id}/decisions",
                headers=requester_headers,
                json={"decision": "approved", "comment": "Requester must not self-approve."},
            )
            assert requester_decision.status_code == 403

            owner_decision = await client.post(
                f"/api/v1/approvals/{approval_id}/decisions",
                headers=owner_headers,
                json={"decision": "approved", "comment": "Approved for bounded advisory execution."},
            )
            assert owner_decision.status_code == 200, owner_decision.text
            assert owner_decision.json()["status"] == "approved"
            assert owner_decision.json()["decisions"][0]["decision"] == "approved"

            queued = await client.get(
                f"/api/v1/runtime/runs/{run_id}",
                headers=owner_headers,
            )
            assert queued.status_code == 200
            assert queued.json()["status"] == "queued"

            worker_response = await client.post(
                "/api/v1/runtime/workers",
                headers=owner_headers,
                json={"name": f"CI worker {suffix[:8]}"},
            )
            assert worker_response.status_code == 201, worker_response.text
            worker = worker_response.json()
            worker_id = worker["id"]
            worker_token = worker["token"]
            assert worker_token.startswith("ptw_")

            worker_headers = {"X-Pentagon-Worker-Token": worker_token}
            invalid_worker = await client.post(
                "/api/v1/runtime/claim",
                headers={"X-Pentagon-Worker-Token": "ptw_invalid-credential"},
                json={"worker_instance_id": "ci-worker-1", "lease_seconds": 60},
            )
            assert invalid_worker.status_code == 401

            claim = await client.post(
                "/api/v1/runtime/claim",
                headers=worker_headers,
                json={"worker_instance_id": "ci-worker-1", "lease_seconds": 60},
            )
            assert claim.status_code == 200, claim.text
            claimed_run = claim.json()["run"]
            assert claimed_run is not None
            assert claimed_run["id"] == run_id
            assert claimed_run["attempt"] == 1
            lease = {
                "worker_instance_id": "ci-worker-1",
                "lease_token": claimed_run["lease_token"],
            }

            wrong_lease = await client.post(
                f"/api/v1/runtime/runs/{run_id}/start",
                headers=worker_headers,
                json={
                    "worker_instance_id": "ci-worker-1",
                    "lease_token": "x" * 48,
                },
            )
            assert wrong_lease.status_code == 409

            started = await client.post(
                f"/api/v1/runtime/runs/{run_id}/start",
                headers=worker_headers,
                json=lease,
            )
            assert started.status_code == 200, started.text
            assert started.json()["status"] == "running"

            heartbeat = await client.post(
                f"/api/v1/runtime/runs/{run_id}/heartbeat",
                headers=worker_headers,
                json=lease,
            )
            assert heartbeat.status_code == 200
            assert heartbeat.json()["cancel_requested"] is False

            completed = await client.post(
                f"/api/v1/runtime/runs/{run_id}/complete",
                headers=worker_headers,
                json={
                    **lease,
                    "output_payload": {
                        "provider": "acceptance-provider",
                        "model": "advisory-test-model",
                        "usage": {"prompt_tokens": 100, "completion_tokens": 50},
                        "latency_ms": 125,
                        "result": "Synthetic governed run completed.",
                    },
                },
            )
            assert completed.status_code == 200, completed.text
            assert completed.json()["status"] == "succeeded"
            assert completed.json()["output_payload"]["result"] == "Synthetic governed run completed."

            replayed_completion = await client.post(
                f"/api/v1/runtime/runs/{run_id}/complete",
                headers=worker_headers,
                json={
                    **lease,
                    "output_payload": {
                        "provider": "acceptance-provider",
                        "model": "advisory-test-model",
                        "usage": {"prompt_tokens": 100, "completion_tokens": 50},
                        "latency_ms": 125,
                    },
                },
            )
            assert replayed_completion.status_code == 409

            usage = await client.get(
                "/api/v1/runtime/usage",
                headers=owner_headers,
            )
            assert usage.status_code == 200
            assert len(usage.json()) == 1
            assert usage.json()[0]["prompt_tokens"] == 100
            assert usage.json()[0]["completion_tokens"] == 50

            events = await client.get(
                f"/api/v1/runtime/runs/{run_id}/events",
                headers=owner_headers,
            )
            assert events.status_code == 200
            event_types = [item["event_type"] for item in events.json()]
            assert "agent_run.requested" in event_types
            assert "agent_run.claimed" in event_types
            assert "agent_run.started" in event_types
            assert "agent_run.heartbeat" in event_types
            assert "agent_run.succeeded" in event_types

            budget = await client.get(
                "/api/v1/runtime/budget",
                headers=owner_headers,
            )
            assert budget.status_code == 200
            assert budget.json()["consumed_tokens"] == 150
            assert budget.json()["reserved_tokens"] == 0

            audit = await client.get(
                "/api/v1/audit/events",
                headers=owner_headers,
                params={"limit": 200},
            )
            assert audit.status_code == 200
            audit_types = {item["event_type"] for item in audit.json()}
            assert "policy.rule.created" in audit_types
            assert "approval.requested" in audit_types
            assert "approval.approved" in audit_types
            assert "worker_credential.created" in audit_types

            # A second run is rejected. It must be cancelled before claim and
            # its pre-run token reservation released rather than consumed.
            rejected_response = await client.post(
                "/api/v1/runtime/runs",
                headers=requester_headers,
                json={
                    **run_payload,
                    "idempotency_key": f"run-{suffix}-rejected",
                },
            )
            assert rejected_response.status_code == 201, rejected_response.text
            rejected_run = rejected_response.json()
            assert rejected_run["status"] == "awaiting_approval"
            rejected_approval_id = rejected_run["approval_request_id"]

            rejected_decision = await client.post(
                f"/api/v1/approvals/{rejected_approval_id}/decisions",
                headers=owner_headers,
                json={"decision": "rejected", "comment": "Acceptance rejection path."},
            )
            assert rejected_decision.status_code == 200
            assert rejected_decision.json()["status"] == "rejected"

            rejected_run_read = await client.get(
                f"/api/v1/runtime/runs/{rejected_run['id']}",
                headers=owner_headers,
            )
            assert rejected_run_read.status_code == 200
            assert rejected_run_read.json()["status"] == "cancelled"

            empty_claim = await client.post(
                "/api/v1/runtime/claim",
                headers=worker_headers,
                json={"worker_instance_id": "ci-worker-1", "lease_seconds": 60},
            )
            assert empty_claim.status_code == 200
            assert empty_claim.json()["run"] is None

            final_budget = await client.get(
                "/api/v1/runtime/budget",
                headers=owner_headers,
            )
            assert final_budget.status_code == 200
            assert final_budget.json()["consumed_tokens"] == 150
            assert final_budget.json()["reserved_tokens"] == 0

            worker_revoke = await client.patch(
                f"/api/v1/runtime/workers/{worker_id}",
                headers=owner_headers,
                json={"is_active": False},
            )
            assert worker_revoke.status_code == 200
            assert worker_revoke.json()["is_active"] is False

            revoked_worker = await client.post(
                "/api/v1/runtime/claim",
                headers=worker_headers,
                json={"worker_instance_id": "ci-worker-1", "lease_seconds": 60},
            )
            assert revoked_worker.status_code == 401

            worker_list = await client.get(
                "/api/v1/runtime/workers",
                headers=owner_headers,
            )
            assert worker_list.status_code == 200
            assert all("token" not in item for item in worker_list.json())

        async with admin_engine.connect() as connection:
            reservations = await connection.execute(
                text(
                    "SELECT status, settled_tokens FROM run_token_reservations "
                    "WHERE workspace_id = :workspace_id"
                ),
                {"workspace_id": workspace_id},
            )
            reservation_rows = reservations.all()
        assert ("settled", 150) in reservation_rows
        assert any(status == "released" and settled_tokens == 0 for status, settled_tokens in reservation_rows)

    finally:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM audit_events WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM agent_run_events WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM model_usage_events WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM run_token_reservations WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM agent_runs WHERE workspace_id = :workspace_id"),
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
                text("DELETE FROM workspace_token_budget_periods WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM workspace_token_budgets WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM worker_credentials WHERE workspace_id = :workspace_id"),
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
                text("DELETE FROM policy_rules WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM workspace_memberships WHERE workspace_id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text(
                    "DELETE FROM organisation_memberships "
                    "WHERE organisation_id = :organisation_id"
                ),
                {"organisation_id": organisation_id},
            )
            await connection.execute(
                text("DELETE FROM workspaces WHERE id = :workspace_id"),
                {"workspace_id": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM organisations WHERE id = :organisation_id"),
                {"organisation_id": organisation_id},
            )
            await connection.execute(
                text("DELETE FROM users WHERE id IN (:owner_id, :requester_id)"),
                {"owner_id": owner_id, "requester_id": requester_id},
            )
        await application_engine.dispose()
        await admin_engine.dispose()
