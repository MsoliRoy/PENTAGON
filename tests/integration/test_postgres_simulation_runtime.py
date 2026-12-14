import os
from uuid import uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from pentagon.api.app import create_app
from pentagon.core.database import engine as application_engine
from pentagon.core.security import hash_password


def trade_result(seed: int, steps: int) -> dict[str, object]:
    return {
        "schema_version": "1.0",
        "scenario_id": "trade",
        "engine": {"name": "Mesa", "version": "3.5.4", "worker_version": "0.1.0"},
        "execution": {
            "seed": seed,
            "steps": steps,
            "time_unit": "synthetic operating day",
            "status": "completed",
        },
        "assumptions": {"data_type": "synthetic", "actor_count": 10},
        "interventions": [],
        "history": [{"step": step} for step in range(steps + 1)],
        "final_metrics": {"total_shortage_units": 0.0},
        "limitations": ["Synthetic model; not a validated forecast."],
    }


@pytest.mark.asyncio
async def test_simulation_run_requires_approval_and_uses_separate_worker_lease() -> None:
    admin_url = os.getenv("MIGRATION_DATABASE_URL")
    if not admin_url:
        pytest.skip("Requires PostgreSQL migration connection.")

    requester_id, approver_id = uuid4(), uuid4()
    organisation_id, workspace_id = uuid4(), uuid4()
    suffix = uuid4().hex
    requester_email = f"simulation-requester-{suffix}@example.test"
    approver_email = f"simulation-approver-{suffix}@example.test"
    password = f"simulation-{suffix}-integration-password"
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
                        "name": "Simulation Requester",
                        "password_hash": hash_password(password),
                    },
                    {
                        "id": approver_id,
                        "email": approver_email,
                        "name": "Simulation Approver",
                        "password_hash": hash_password(password),
                    },
                ],
            )
            await connection.execute(
                text(
                    "INSERT INTO organisations (id, kind, legal_name, slug) "
                    "VALUES (:id, 'company', 'Simulation Test Org', :slug)"
                ),
                {"id": organisation_id, "slug": f"simulation-org-{suffix}"},
            )
            await connection.execute(
                text(
                    "INSERT INTO workspaces (id, organisation_id, name, slug) "
                    "VALUES (:id, :org_id, 'Simulation Workspace', :slug)"
                ),
                {
                    "id": workspace_id,
                    "org_id": organisation_id,
                    "slug": f"simulation-workspace-{suffix}",
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO organisation_memberships "
                    "(id, organisation_id, user_id, role_key, status) "
                    "VALUES (:id, :org_id, :user_id, :role, 'active')"
                ),
                [
                    {
                        "id": uuid4(),
                        "org_id": organisation_id,
                        "user_id": requester_id,
                        "role": "owner",
                    },
                    {
                        "id": uuid4(),
                        "org_id": organisation_id,
                        "user_id": approver_id,
                        "role": "admin",
                    },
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
            scope_headers = {
                "X-Organisation-ID": str(organisation_id),
                "X-Workspace-ID": str(workspace_id),
            }
            requester_headers = {
                **scope_headers,
                "Authorization": f"Bearer {requester_login.json()['access_token']}",
            }
            approver_headers = {
                **scope_headers,
                "Authorization": f"Bearer {approver_login.json()['access_token']}",
            }

            policy = await client.post(
                "/api/v1/policy/rules",
                headers=requester_headers,
                json={
                    "action_key": "foresight.simulation.run",
                    "effect": "require_approval",
                    "risk_level": "medium",
                    "required_approvals": 1,
                    "approver_roles": ["admin"],
                    "allow_requester_approval": False,
                    "approval_ttl_minutes": 60,
                },
            )
            assert policy.status_code == 201

            scenario_response = await client.post(
                "/api/v1/foresight/scenarios",
                headers=requester_headers,
                json={
                    "scenario_key": "trade-corridor",
                    "title": "Synthetic East Africa Trade Corridor",
                    "description": "Bounded synthetic trade-disruption scenario.",
                },
            )
            assert scenario_response.status_code == 201
            scenario_id = scenario_response.json()["id"]

            version_response = await client.post(
                f"/api/v1/foresight/scenarios/{scenario_id}/versions",
                headers=requester_headers,
                json={"scenario_type": "trade", "specification": {}},
            )
            assert version_response.status_code == 201
            version_id = version_response.json()["id"]

            credential_response = await client.post(
                "/api/v1/foresight/workers",
                headers=requester_headers,
                json={"name": "CI Mesa worker"},
            )
            assert credential_response.status_code == 201
            credential = credential_response.json()
            worker_token = credential["token"]
            assert credential["worker_kind"] == "simulation"
            worker_headers = {"X-Pentagon-Worker-Token": worker_token}

            # A simulation credential must not be able to claim advisory jobs.
            advisory_claim = await client.post(
                "/api/v1/runtime/claim",
                headers=worker_headers,
                json={"worker_instance_id": "mesa-ci-01", "lease_seconds": 60},
            )
            assert advisory_claim.status_code == 403

            first_run_response = await client.post(
                "/api/v1/foresight/runs",
                headers=requester_headers,
                json={
                    "scenario_version_id": version_id,
                    "idempotency_key": f"mesa-run-a-{suffix}",
                    "seed": 42,
                    "steps": 2,
                },
            )
            assert first_run_response.status_code == 201
            first_run = first_run_response.json()
            assert first_run["status"] == "awaiting_approval"
            assert first_run["approval_request_id"]

            replay = await client.post(
                "/api/v1/foresight/runs",
                headers=requester_headers,
                json={
                    "scenario_version_id": version_id,
                    "idempotency_key": f"mesa-run-a-{suffix}",
                    "seed": 42,
                    "steps": 2,
                },
            )
            assert replay.status_code == 201
            assert replay.json()["id"] == first_run["id"]

            conflicting_replay = await client.post(
                "/api/v1/foresight/runs",
                headers=requester_headers,
                json={
                    "scenario_version_id": version_id,
                    "idempotency_key": f"mesa-run-a-{suffix}",
                    "seed": 99,
                    "steps": 2,
                },
            )
            assert conflicting_replay.status_code == 409

            premature_claim = await client.post(
                "/api/v1/foresight/worker/claim",
                headers=worker_headers,
                json={"worker_instance_id": "mesa-ci-01", "lease_seconds": 60},
            )
            assert premature_claim.status_code == 200
            assert premature_claim.json()["run"] is None

            approval_response = await client.post(
                f"/api/v1/approvals/{first_run['approval_request_id']}/decisions",
                headers=approver_headers,
                json={
                    "decision": "approved",
                    "comment": "Approved for a controlled synthetic simulation.",
                },
            )
            assert approval_response.status_code == 200
            assert approval_response.json()["status"] == "approved"

            queued = await client.get(
                f"/api/v1/foresight/runs/{first_run['id']}",
                headers=requester_headers,
            )
            assert queued.status_code == 200
            assert queued.json()["status"] == "queued"

            claim = await client.post(
                "/api/v1/foresight/worker/claim",
                headers=worker_headers,
                json={"worker_instance_id": "mesa-ci-01", "lease_seconds": 60},
            )
            assert claim.status_code == 200
            claimed = claim.json()["run"]
            assert claimed["id"] == first_run["id"]
            assert claimed["lease_generation"] == 1
            lease = {
                "worker_instance_id": "mesa-ci-01",
                "lease_token": claimed["lease_token"],
                "lease_generation": claimed["lease_generation"],
            }

            started = await client.post(
                f"/api/v1/foresight/worker/runs/{first_run['id']}/start",
                headers=worker_headers,
                json=lease,
            )
            assert started.status_code == 200
            assert started.json()["status"] == "running"

            completed = await client.post(
                f"/api/v1/foresight/worker/runs/{first_run['id']}/complete",
                headers=worker_headers,
                json={**lease, "result_payload": trade_result(seed=42, steps=2)},
            )
            assert completed.status_code == 200
            assert completed.json()["status"] == "completed"

            result_response = await client.get(
                f"/api/v1/foresight/runs/{first_run['id']}/results",
                headers=requester_headers,
            )
            assert result_response.status_code == 200
            assert result_response.json()["accepted_attempt_generation"] == 1
            assert result_response.json()["manifest_hash"] == first_run["manifest_hash"]

            stale_complete = await client.post(
                f"/api/v1/foresight/worker/runs/{first_run['id']}/complete",
                headers=worker_headers,
                json={**lease, "result_payload": trade_result(seed=42, steps=2)},
            )
            assert stale_complete.status_code == 409

            second_run_response = await client.post(
                "/api/v1/foresight/runs",
                headers=requester_headers,
                json={
                    "scenario_version_id": version_id,
                    "idempotency_key": f"mesa-run-b-{suffix}",
                    "seed": 7,
                    "steps": 1,
                },
            )
            assert second_run_response.status_code == 201
            second_run = second_run_response.json()

            second_approval = await client.post(
                f"/api/v1/approvals/{second_run['approval_request_id']}/decisions",
                headers=approver_headers,
                json={
                    "decision": "approved",
                    "comment": "Approved for cancellation-race validation.",
                },
            )
            assert second_approval.status_code == 200

            second_claim_response = await client.post(
                "/api/v1/foresight/worker/claim",
                headers=worker_headers,
                json={"worker_instance_id": "mesa-ci-01", "lease_seconds": 60},
            )
            assert second_claim_response.status_code == 200
            second_claimed = second_claim_response.json()["run"]
            assert second_claimed["id"] == second_run["id"]
            second_lease = {
                "worker_instance_id": "mesa-ci-01",
                "lease_token": second_claimed["lease_token"],
                "lease_generation": second_claimed["lease_generation"],
            }

            cancelled = await client.post(
                f"/api/v1/foresight/runs/{second_run['id']}/cancel",
                headers=requester_headers,
            )
            assert cancelled.status_code == 200
            assert cancelled.json()["status"] == "cancelling"

            start_after_cancel = await client.post(
                f"/api/v1/foresight/worker/runs/{second_run['id']}/start",
                headers=worker_headers,
                json=second_lease,
            )
            assert start_after_cancel.status_code == 409

            cancellation_heartbeat = await client.post(
                f"/api/v1/foresight/worker/runs/{second_run['id']}/heartbeat",
                headers=worker_headers,
                json=second_lease,
            )
            assert cancellation_heartbeat.status_code == 200
            assert cancellation_heartbeat.json()["cancel_requested"] is True

            cancellation_ack = await client.post(
                f"/api/v1/foresight/worker/runs/{second_run['id']}/cancelled",
                headers=worker_headers,
                json=second_lease,
            )
            assert cancellation_ack.status_code == 200
            assert cancellation_ack.json()["status"] == "cancelled"

            credential_list = await client.get(
                "/api/v1/foresight/workers",
                headers=requester_headers,
            )
            assert credential_list.status_code == 200
            assert any(item["id"] == credential["id"] for item in credential_list.json())

            revoked = await client.patch(
                f"/api/v1/foresight/workers/{credential['id']}",
                headers=requester_headers,
                json={"is_active": False},
            )
            assert revoked.status_code == 200
            assert revoked.json()["is_active"] is False

            revoked_claim = await client.post(
                "/api/v1/foresight/worker/claim",
                headers=worker_headers,
                json={"worker_instance_id": "mesa-ci-01", "lease_seconds": 60},
            )
            assert revoked_claim.status_code == 401
    finally:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text(
                    "DELETE FROM simulation_results WHERE run_id IN "
                    "(SELECT id FROM simulation_runs WHERE workspace_id = :workspace)"
                ),
                {"workspace": workspace_id},
            )
            await connection.execute(
                text(
                    "DELETE FROM simulation_run_events WHERE run_id IN "
                    "(SELECT id FROM simulation_runs WHERE workspace_id = :workspace)"
                ),
                {"workspace": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM simulation_runs WHERE workspace_id = :workspace"),
                {"workspace": workspace_id},
            )
            await connection.execute(
                text(
                    "DELETE FROM simulation_scenario_versions WHERE workspace_id = :workspace"
                ),
                {"workspace": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM simulation_scenarios WHERE workspace_id = :workspace"),
                {"workspace": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM worker_credentials WHERE workspace_id = :workspace"),
                {"workspace": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM approval_decisions WHERE workspace_id = :workspace"),
                {"workspace": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM approval_requests WHERE workspace_id = :workspace"),
                {"workspace": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM policy_rules WHERE workspace_id = :workspace"),
                {"workspace": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM audit_events WHERE workspace_id = :workspace"),
                {"workspace": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM workspace_memberships WHERE workspace_id = :workspace"),
                {"workspace": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM organisation_memberships WHERE organisation_id = :org"),
                {"org": organisation_id},
            )
            await connection.execute(
                text("DELETE FROM workspaces WHERE id = :workspace"),
                {"workspace": workspace_id},
            )
            await connection.execute(
                text("DELETE FROM organisations WHERE id = :organisation"),
                {"organisation": organisation_id},
            )
            await connection.execute(
                text("DELETE FROM users WHERE id IN (:requester, :approver)"),
                {"requester": requester_id, "approver": approver_id},
            )
        await admin_engine.dispose()
        await application_engine.dispose()
