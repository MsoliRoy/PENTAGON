import json
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


@pytest.mark.asyncio
async def test_simulation_tables_enforce_workspace_rls() -> None:
    admin_url = os.getenv("MIGRATION_DATABASE_URL")
    app_url = os.getenv("PENTAGON_TEST_APP_DATABASE_URL")
    if not admin_url or not app_url:
        pytest.skip("Simulation RLS test requires PostgreSQL migration and app URLs.")

    user_a, user_b = uuid4(), uuid4()
    org_a, org_b = uuid4(), uuid4()
    workspace_a, workspace_b = uuid4(), uuid4()
    scenario_a, scenario_b = uuid4(), uuid4()
    version_a, version_b = uuid4(), uuid4()
    run_a, run_b = uuid4(), uuid4()
    event_a, event_b = uuid4(), uuid4()
    result_a, result_b = uuid4(), uuid4()
    suffix = uuid4().hex
    admin_engine = create_async_engine(admin_url)
    app_engine = create_async_engine(app_url)
    now = datetime.now(UTC)

    try:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO users (id, email, display_name, password_hash) "
                    "VALUES (:id, :email, :name, 'test-hash')"
                ),
                [
                    {
                        "id": user_a,
                        "email": f"sim-a-{suffix}@example.test",
                        "name": "Simulation A",
                    },
                    {
                        "id": user_b,
                        "email": f"sim-b-{suffix}@example.test",
                        "name": "Simulation B",
                    },
                ],
            )
            await connection.execute(
                text(
                    "INSERT INTO organisations (id, kind, legal_name, slug) "
                    "VALUES (:id, 'company', :name, :slug)"
                ),
                [
                    {"id": org_a, "name": "Simulation A", "slug": f"sim-org-a-{suffix}"},
                    {"id": org_b, "name": "Simulation B", "slug": f"sim-org-b-{suffix}"},
                ],
            )
            await connection.execute(
                text(
                    "INSERT INTO workspaces (id, organisation_id, name, slug) "
                    "VALUES (:id, :org, :name, :slug)"
                ),
                [
                    {
                        "id": workspace_a,
                        "org": org_a,
                        "name": "Simulation A",
                        "slug": f"sim-ws-a-{suffix}",
                    },
                    {
                        "id": workspace_b,
                        "org": org_b,
                        "name": "Simulation B",
                        "slug": f"sim-ws-b-{suffix}",
                    },
                ],
            )

            for organisation_id, workspace_id, user_id, scenario_id, version_id, run_id, event_id, result_id, label in (
                (org_a, workspace_a, user_a, scenario_a, version_a, run_a, event_a, result_a, "a"),
                (org_b, workspace_b, user_b, scenario_b, version_b, run_b, event_b, result_b, "b"),
            ):
                await connection.execute(
                    text(
                        "INSERT INTO simulation_scenarios "
                        "(id, organisation_id, workspace_id, created_by, scenario_key, title, status) "
                        "VALUES (:id, :org, :workspace, :user, :key, :title, 'published')"
                    ),
                    {
                        "id": scenario_id,
                        "org": organisation_id,
                        "workspace": workspace_id,
                        "user": user_id,
                        "key": f"sim-{label}-{suffix}",
                        "title": f"Scenario {label}",
                    },
                )
                await connection.execute(
                    text(
                        "INSERT INTO simulation_scenario_versions "
                        "(id, organisation_id, workspace_id, scenario_id, created_by, version, "
                        "scenario_type, specification, specification_hash, is_published) "
                        "VALUES (:id, :org, :workspace, :scenario, :user, 1, 'trade', "
                        "CAST(:specification AS json), :hash, true)"
                    ),
                    {
                        "id": version_id,
                        "org": organisation_id,
                        "workspace": workspace_id,
                        "scenario": scenario_id,
                        "user": user_id,
                        "specification": "{}",
                        "hash": "a" * 64,
                    },
                )
                await connection.execute(
                    text(
                        "INSERT INTO simulation_runs "
                        "(id, organisation_id, workspace_id, scenario_id, scenario_version_id, "
                        "requested_by, approval_request_id, idempotency_key, request_hash, "
                        "scenario_type, seed, steps, manifest, manifest_hash, status, "
                        "attempt_count, max_attempts, hard_deadline_at, lease_generation, event_sequence) "
                        "VALUES (:id, :org, :workspace, :scenario, :version, :user, NULL, :key, "
                        ":request_hash, 'trade', 42, 1, CAST(:manifest AS json), :manifest_hash, "
                        "'completed', 1, 2, :deadline, 1, 1)"
                    ),
                    {
                        "id": run_id,
                        "org": organisation_id,
                        "workspace": workspace_id,
                        "scenario": scenario_id,
                        "version": version_id,
                        "user": user_id,
                        "key": f"run-{label}-{suffix}",
                        "request_hash": "b" * 64,
                        "manifest": json.dumps({"scope": label}),
                        "manifest_hash": "c" * 64,
                        "deadline": now + timedelta(minutes=10),
                    },
                )
                await connection.execute(
                    text(
                        "INSERT INTO simulation_run_events "
                        "(id, organisation_id, workspace_id, run_id, attempt_generation, "
                        "sequence, event_type, payload) "
                        "VALUES (:id, :org, :workspace, :run, 1, 1, 'test', CAST(:payload AS json))"
                    ),
                    {
                        "id": event_id,
                        "org": organisation_id,
                        "workspace": workspace_id,
                        "run": run_id,
                        "payload": json.dumps({"scope": label}),
                    },
                )
                await connection.execute(
                    text(
                        "INSERT INTO simulation_results "
                        "(id, organisation_id, workspace_id, run_id, accepted_attempt_generation, "
                        "manifest_hash, result_hash, result_payload) "
                        "VALUES (:id, :org, :workspace, :run, 1, :manifest_hash, :result_hash, "
                        "CAST(:payload AS json))"
                    ),
                    {
                        "id": result_id,
                        "org": organisation_id,
                        "workspace": workspace_id,
                        "run": run_id,
                        "manifest_hash": "c" * 64,
                        "result_hash": "d" * 64,
                        "payload": json.dumps({"scope": label}),
                    },
                )

        async with app_engine.connect() as connection:
            async with connection.begin():
                table_names = (
                    "simulation_scenarios",
                    "simulation_scenario_versions",
                    "simulation_runs",
                    "simulation_run_events",
                    "simulation_results",
                )
                for table in table_names:
                    unscoped = (
                        await connection.execute(text(f"SELECT id FROM {table}"))
                    ).scalars().all()
                    assert unscoped == []

                await connection.execute(
                    text("SELECT set_config('app.organisation_id', :value, true)"),
                    {"value": str(org_a)},
                )
                await connection.execute(
                    text("SELECT set_config('app.workspace_id', :value, true)"),
                    {"value": str(workspace_a)},
                )
                expected = {
                    "simulation_scenarios": scenario_a,
                    "simulation_scenario_versions": version_a,
                    "simulation_runs": run_a,
                    "simulation_run_events": event_a,
                    "simulation_results": result_a,
                }
                for table, record_id in expected.items():
                    visible = (
                        await connection.execute(text(f"SELECT id FROM {table}"))
                    ).scalars().all()
                    assert visible == [record_id]

    finally:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM simulation_results WHERE run_id IN (:a, :b)"),
                {"a": run_a, "b": run_b},
            )
            await connection.execute(
                text("DELETE FROM simulation_run_events WHERE run_id IN (:a, :b)"),
                {"a": run_a, "b": run_b},
            )
            await connection.execute(
                text("DELETE FROM simulation_runs WHERE id IN (:a, :b)"),
                {"a": run_a, "b": run_b},
            )
            await connection.execute(
                text("DELETE FROM simulation_scenario_versions WHERE id IN (:a, :b)"),
                {"a": version_a, "b": version_b},
            )
            await connection.execute(
                text("DELETE FROM simulation_scenarios WHERE id IN (:a, :b)"),
                {"a": scenario_a, "b": scenario_b},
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
