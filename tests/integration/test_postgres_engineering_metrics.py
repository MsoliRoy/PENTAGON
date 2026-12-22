import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from pentagon.engineering.service import get_engineering_metrics


@pytest.mark.asyncio
async def test_postgres_metrics_are_tenant_scoped_and_do_not_write_budget_rows() -> None:
    migration_url = os.getenv("MIGRATION_DATABASE_URL")
    if not migration_url:
        pytest.skip("PostgreSQL engineering metrics test requires MIGRATION_DATABASE_URL.")

    user_a, user_b = uuid4(), uuid4()
    org_a, org_b = uuid4(), uuid4()
    workspace_a, workspace_b = uuid4(), uuid4()
    objective_a, objective_b = uuid4(), uuid4()
    agent_a, agent_b = uuid4(), uuid4()
    task_a, task_b = uuid4(), uuid4()
    run_a, run_b = uuid4(), uuid4()
    usage_a, usage_b = uuid4(), uuid4()
    suffix = uuid4().hex
    now = datetime.now(UTC)
    created_at = now - timedelta(minutes=10)
    started_at = now - timedelta(minutes=5)
    completed_at = now - timedelta(minutes=4)
    app_url = os.getenv("PENTAGON_TEST_APP_DATABASE_URL") or os.getenv("DATABASE_URL")
    if not app_url:
        pytest.skip("PostgreSQL engineering metrics test requires DATABASE_URL.")

    admin_engine = create_async_engine(migration_url)
    app_engine = create_async_engine(app_url, pool_pre_ping=True)

    try:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text(
                    "INSERT INTO users (id, email, display_name, password_hash, is_active) "
                    "VALUES (:id_a, :email_a, 'Metrics A', 'not-used', true), "
                    "(:id_b, :email_b, 'Metrics B', 'not-used', true)"
                ),
                {
                    "id_a": user_a,
                    "email_a": f"metrics-a-{suffix}@example.test",
                    "id_b": user_b,
                    "email_b": f"metrics-b-{suffix}@example.test",
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO organisations (id, kind, legal_name, slug) VALUES "
                    "(:org_a, 'company', 'Metrics A', :slug_a), "
                    "(:org_b, 'company', 'Metrics B', :slug_b)"
                ),
                {"org_a": org_a, "slug_a": f"metrics-a-{suffix}",
                 "org_b": org_b, "slug_b": f"metrics-b-{suffix}"},
            )
            await connection.execute(
                text(
                    "INSERT INTO workspaces (id, organisation_id, name, slug) VALUES "
                    "(:ws_a, :org_a, 'Metrics A', :slug_a), "
                    "(:ws_b, :org_b, 'Metrics B', :slug_b)"
                ),
                {"ws_a": workspace_a, "org_a": org_a, "slug_a": f"metrics-ws-a-{suffix}",
                 "ws_b": workspace_b, "org_b": org_b, "slug_b": f"metrics-ws-b-{suffix}"},
            )
            await connection.execute(
                text(
                    "INSERT INTO organisation_memberships "
                    "(id, organisation_id, user_id, role_key, status) VALUES "
                    "(:m1, :org_a, :user_a, 'owner', 'active'), "
                    "(:m2, :org_b, :user_b, 'owner', 'active')"
                ),
                {"m1": uuid4(), "org_a": org_a, "user_a": user_a,
                 "m2": uuid4(), "org_b": org_b, "user_b": user_b},
            )
            await connection.execute(
                text(
                    "INSERT INTO workspace_memberships "
                    "(id, workspace_id, user_id, role_key, status) VALUES "
                    "(:m1, :ws_a, :user_a, 'owner', 'active'), "
                    "(:m2, :ws_b, :user_b, 'owner', 'active')"
                ),
                {"m1": uuid4(), "ws_a": workspace_a, "user_a": user_a,
                 "m2": uuid4(), "ws_b": workspace_b, "user_b": user_b},
            )
            await connection.execute(
                text(
                    "INSERT INTO objectives "
                    "(id, organisation_id, workspace_id, created_by, title) VALUES "
                    "(:id_a, :org_a, :ws_a, :user_a, 'Metrics objective A'), "
                    "(:id_b, :org_b, :ws_b, :user_b, 'Metrics objective B')"
                ),
                {"id_a": objective_a, "org_a": org_a, "ws_a": workspace_a, "user_a": user_a,
                 "id_b": objective_b, "org_b": org_b, "ws_b": workspace_b, "user_b": user_b},
            )
            await connection.execute(
                text(
                    "INSERT INTO agents "
                    "(id, organisation_id, workspace_id, created_by, agent_key, name, status, "
                    "execution_mode, capabilities, requested_tools, tool_grants) VALUES "
                    "(:id_a, :org_a, :ws_a, :user_a, 'metrics-a', 'Metrics Agent A', "
                    "'active', 'advisory', '[]'::json, '[]'::json, '[]'::json), "
                    "(:id_b, :org_b, :ws_b, :user_b, 'metrics-b', 'Metrics Agent B', "
                    "'active', 'advisory', '[]'::json, '[]'::json, '[]'::json)"
                ),
                {"id_a": agent_a, "org_a": org_a, "ws_a": workspace_a, "user_a": user_a,
                 "id_b": agent_b, "org_b": org_b, "ws_b": workspace_b, "user_b": user_b},
            )
            await connection.execute(
                text(
                    "INSERT INTO tasks "
                    "(id, organisation_id, workspace_id, objective_id, created_by, title, "
                    "status, priority, position, dependencies) VALUES "
                    "(:id_a, :org_a, :ws_a, :objective_a, :user_a, 'Metrics task A', "
                    "'completed', 'normal', 0, '[]'::json), "
                    "(:id_b, :org_b, :ws_b, :objective_b, :user_b, 'Metrics task B', "
                    "'completed', 'normal', 0, '[]'::json)"
                ),
                {"id_a": task_a, "org_a": org_a, "ws_a": workspace_a,
                 "objective_a": objective_a, "user_a": user_a,
                 "id_b": task_b, "org_b": org_b, "ws_b": workspace_b,
                 "objective_b": objective_b, "user_b": user_b},
            )
            await connection.execute(
                text(
                    "INSERT INTO agent_runs "
                    "(id, organisation_id, workspace_id, task_id, agent_id, requested_by, "
                    "idempotency_key, status, input_payload, input_hash, attempt_count, "
                    "max_attempts, max_runtime_seconds, hard_deadline_at, started_at, "
                    "completed_at, created_at, updated_at) VALUES "
                    "(:id_a, :org_a, :ws_a, :task_a, :agent_a, :user_a, :key_a, "
                    "'succeeded', '{}'::json, :hash_a, 1, 3, 900, :deadline, :started, "
                    ":completed, :created, :completed), "
                    "(:id_b, :org_b, :ws_b, :task_b, :agent_b, :user_b, :key_b, "
                    "'failed', '{}'::json, :hash_b, 1, 3, 900, :deadline, :started, "
                    ":completed, :created, :completed)"
                ),
                {
                    "id_a": run_a, "org_a": org_a, "ws_a": workspace_a, "task_a": task_a,
                    "agent_a": agent_a, "user_a": user_a, "key_a": f"metrics-a-{suffix}",
                    "hash_a": "a" * 64, "id_b": run_b, "org_b": org_b, "ws_b": workspace_b,
                    "task_b": task_b, "agent_b": agent_b, "user_b": user_b,
                    "key_b": f"metrics-b-{suffix}", "hash_b": "b" * 64,
                    "deadline": now + timedelta(hours=1), "started": started_at,
                    "completed": completed_at, "created": created_at,
                },
            )
            await connection.execute(
                text(
                    "INSERT INTO model_usage_events "
                    "(id, organisation_id, workspace_id, run_id, agent_id, provider, model, "
                    "prompt_tokens, completion_tokens, latency_ms, source, created_at) VALUES "
                    "(:id_a, :org_a, :ws_a, :run_a, :agent_a, 'test-provider', 'test-model', "
                    "100, 50, 120, 'worker', :created), "
                    "(:id_b, :org_b, :ws_b, :run_b, :agent_b, 'other-provider', 'other-model', "
                    "900, 900, 900, 'worker', :created)"
                ),
                {"id_a": usage_a, "org_a": org_a, "ws_a": workspace_a, "run_a": run_a,
                 "agent_a": agent_a, "id_b": usage_b, "org_b": org_b, "ws_b": workspace_b,
                 "run_b": run_b, "agent_b": agent_b, "created": created_at},
            )

        async with AsyncSession(app_engine, expire_on_commit=False) as session:
            await session.execute(
                text("SELECT set_config('app.user_id', :value, true)"),
                {"value": str(user_a)},
            )
            await session.execute(
                text("SELECT set_config('app.organisation_id', :value, true)"),
                {"value": str(org_a)},
            )
            await session.execute(
                text("SELECT set_config('app.workspace_id', :value, true)"),
                {"value": str(workspace_a)},
            )
            metrics = await get_engineering_metrics(
                session, org_a, workspace_a, days=7, now=now
            )

        assert metrics["runs"]["total"] == 1
        assert metrics["runs"]["succeeded"] == 1
        assert metrics["runs"]["failed"] == 0
        assert metrics["usage"]["total_tokens"] == 150
        assert metrics["agents_registered"] == 1
        assert metrics["agents"][0]["name"] == "Metrics Agent A"
        assert metrics["tasks"]["total"] == 1

        async with admin_engine.connect() as connection:
            budget_count = await connection.scalar(
                text(
                    "SELECT count(*) FROM workspace_token_budgets "
                    "WHERE organisation_id = :org_id AND workspace_id = :workspace_id"
                ),
                {"org_id": org_a, "workspace_id": workspace_a},
            )
            period_count = await connection.scalar(
                text(
                    "SELECT count(*) FROM workspace_token_budget_periods "
                    "WHERE organisation_id = :org_id AND workspace_id = :workspace_id"
                ),
                {"org_id": org_a, "workspace_id": workspace_a},
            )
        assert budget_count == 0
        assert period_count == 0

    finally:
        async with admin_engine.begin() as connection:
            await connection.execute(
                text("DELETE FROM model_usage_events WHERE id IN (:a, :b)"),
                {"a": usage_a, "b": usage_b},
            )
            await connection.execute(
                text("DELETE FROM agent_runs WHERE id IN (:a, :b)"),
                {"a": run_a, "b": run_b},
            )
            await connection.execute(
                text("DELETE FROM tasks WHERE id IN (:a, :b)"),
                {"a": task_a, "b": task_b},
            )
            await connection.execute(
                text("DELETE FROM objectives WHERE id IN (:a, :b)"),
                {"a": objective_a, "b": objective_b},
            )
            await connection.execute(
                text("DELETE FROM agents WHERE id IN (:a, :b)"),
                {"a": agent_a, "b": agent_b},
            )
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
        await app_engine.dispose()
        await admin_engine.dispose()
