"""PostgreSQL-backed acceptance tests for the read-only engineering metrics path.

Requires MIGRATION_DATABASE_URL (admin/migrator) and PENTAGON_TEST_APP_DATABASE_URL
(runtime role with RLS enforced). Skips when they are absent, like the other
integration suites in this repository.
"""

import asyncio
import os
import time
from datetime import UTC, date, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from pentagon.api.app import create_app
from pentagon.core.config import settings
from pentagon.core.request_context import RequestContext
from pentagon.core.security import hash_password
from pentagon.engineering.router import read_engineering_metrics
from pentagon.engineering.service import get_engineering_metrics
from pentagon.runtime import budget_service


def _urls() -> tuple[str, str]:
    admin_url = os.getenv("MIGRATION_DATABASE_URL")
    app_url = os.getenv("PENTAGON_TEST_APP_DATABASE_URL")
    if not admin_url or not app_url:
        pytest.skip("PostgreSQL metrics tests require migration and runtime database URLs.")
    return admin_url, app_url


def _month_start() -> date:
    now = datetime.now(UTC)
    return date(now.year, now.month, 1)


async def _app_session(app_url: str, organisation_id: UUID, workspace_id: UUID) -> AsyncSession:
    engine = create_async_engine(app_url)
    session = async_sessionmaker(engine, expire_on_commit=False)()
    await session.execute(
        text("SELECT set_config('app.organisation_id', :value, false)"),
        {"value": str(organisation_id)},
    )
    await session.execute(
        text("SELECT set_config('app.workspace_id', :value, false)"),
        {"value": str(workspace_id)},
    )
    return session


async def _seed_scope(admin_engine) -> tuple[UUID, UUID, UUID]:
    user_id, organisation_id, workspace_id = uuid4(), uuid4(), uuid4()
    suffix = uuid4().hex
    async with admin_engine.begin() as connection:
        await connection.execute(
            text(
                "INSERT INTO users (id, email, display_name, password_hash) "
                "VALUES (:id, :email, 'Metrics Tester', 'test-hash')"
            ),
            {"id": user_id, "email": f"metrics-{suffix}@example.test"},
        )
        await connection.execute(
            text(
                "INSERT INTO organisations (id, kind, legal_name, slug) "
                "VALUES (:id, 'company', 'Metrics Org', :slug)"
            ),
            {"id": organisation_id, "slug": f"metrics-org-{suffix}"},
        )
        await connection.execute(
            text(
                "INSERT INTO workspaces (id, organisation_id, name, slug) "
                "VALUES (:id, :organisation_id, 'Metrics Workspace', :slug)"
            ),
            {"id": workspace_id, "organisation_id": organisation_id, "slug": f"metrics-ws-{suffix}"},
        )
    return user_id, organisation_id, workspace_id


async def _seed_budget(admin_engine, organisation_id: UUID, workspace_id: UUID, *, limit: int) -> None:
    async with admin_engine.begin() as connection:
        await connection.execute(
            text(
                "INSERT INTO workspace_token_budgets "
                "(organisation_id, workspace_id, monthly_limit_tokens, enabled) "
                "VALUES (:organisation_id, :workspace_id, :limit, true)"
            ),
            {"organisation_id": organisation_id, "workspace_id": workspace_id, "limit": limit},
        )


async def _seed_period(
    admin_engine,
    organisation_id: UUID,
    workspace_id: UUID,
    *,
    limit: int,
    reserved: int,
    consumed: int,
) -> None:
    async with admin_engine.begin() as connection:
        await connection.execute(
            text(
                "INSERT INTO workspace_token_budget_periods "
                "(organisation_id, workspace_id, period_start, monthly_limit_tokens, "
                " reserved_tokens, consumed_tokens) "
                "VALUES (:organisation_id, :workspace_id, :start, :limit, :reserved, :consumed)"
            ),
            {
                "organisation_id": organisation_id,
                "workspace_id": workspace_id,
                "start": _month_start(),
                "limit": limit,
                "reserved": reserved,
                "consumed": consumed,
            },
        )


async def _budget_rows(admin_engine, organisation_id: UUID) -> tuple[list[tuple], list[tuple]]:
    async with admin_engine.connect() as connection:
        budgets = (
            await connection.execute(
                text(
                    "SELECT monthly_limit_tokens, enabled FROM workspace_token_budgets "
                    "WHERE organisation_id = :org ORDER BY id"
                ),
                {"org": organisation_id},
            )
        ).all()
        periods = (
            await connection.execute(
                text(
                    "SELECT monthly_limit_tokens, reserved_tokens, consumed_tokens "
                    "FROM workspace_token_budget_periods WHERE organisation_id = :org ORDER BY id"
                ),
                {"org": organisation_id},
            )
        ).all()
    return [tuple(row) for row in budgets], [tuple(row) for row in periods]


async def _cleanup(admin_engine, organisation_ids: list[UUID], user_ids: list[UUID]) -> None:
    async with admin_engine.begin() as connection:
        for organisation_id in organisation_ids:
            for statement in (
                "DELETE FROM run_token_reservations WHERE organisation_id = :org",
                "DELETE FROM model_usage_events WHERE organisation_id = :org",
                "DELETE FROM agent_runs WHERE organisation_id = :org",
                "DELETE FROM tasks WHERE organisation_id = :org",
                "DELETE FROM agents WHERE organisation_id = :org",
                "DELETE FROM objectives WHERE organisation_id = :org",
                "DELETE FROM workspace_token_budget_periods WHERE organisation_id = :org",
                "DELETE FROM workspace_token_budgets WHERE organisation_id = :org",
                "DELETE FROM workspace_memberships WHERE workspace_id IN "
                "(SELECT id FROM workspaces WHERE organisation_id = :org)",
                "DELETE FROM organisation_memberships WHERE organisation_id = :org",
                "DELETE FROM workspaces WHERE organisation_id = :org",
                "DELETE FROM organisations WHERE id = :org",
            ):
                await connection.execute(text(statement), {"org": organisation_id})
        for user_id in user_ids:
            await connection.execute(text("DELETE FROM users WHERE id = :id"), {"id": user_id})


@pytest.mark.asyncio
async def test_snapshot_reports_four_budget_states_without_writing() -> None:
    admin_url, app_url = _urls()
    admin_engine = create_async_engine(admin_url)
    user_id, organisation_id, workspace_id = await _seed_scope(admin_engine)
    try:
        # State 0: nothing exists.
        session = await _app_session(app_url, organisation_id, workspace_id)
        try:
            state0 = await budget_service.get_workspace_budget_snapshot(
                session, organisation_id, workspace_id
            )
        finally:
            await session.close()
        assert state0["monthly_limit_tokens"] == settings.default_monthly_token_budget
        assert state0["remaining_tokens"] == settings.default_monthly_token_budget
        assert await _budget_rows(admin_engine, organisation_id) == ([], [])

        # State 1: budget only.
        await _seed_budget(admin_engine, organisation_id, workspace_id, limit=250_000)
        session = await _app_session(app_url, organisation_id, workspace_id)
        try:
            state1 = await budget_service.get_workspace_budget_snapshot(
                session, organisation_id, workspace_id
            )
        finally:
            await session.close()
        assert state1["monthly_limit_tokens"] == 250_000
        assert state1["remaining_tokens"] == 250_000
        assert state1["period_start"] == _month_start()
        budgets, periods = await _budget_rows(admin_engine, organisation_id)
        assert budgets == [(250_000, True)]
        assert periods == []

        # State 2: budget and period.
        await _seed_period(
            admin_engine, organisation_id, workspace_id, limit=200_000, reserved=30_000, consumed=40_000
        )
        session = await _app_session(app_url, organisation_id, workspace_id)
        try:
            state2 = await budget_service.get_workspace_budget_snapshot(
                session, organisation_id, workspace_id
            )
        finally:
            await session.close()
        assert state2 == {
            "enabled": True,
            "monthly_limit_tokens": 200_000,
            "period_start": _month_start(),
            "reserved_tokens": 30_000,
            "consumed_tokens": 40_000,
            "remaining_tokens": 130_000,
        }

        # State 3: exhausted period clamps at zero.
        async with admin_engine.begin() as connection:
            await connection.execute(
                text(
                    "UPDATE workspace_token_budget_periods SET consumed_tokens = 190000, "
                    "reserved_tokens = 20000 WHERE organisation_id = :org"
                ),
                {"org": organisation_id},
            )
        session = await _app_session(app_url, organisation_id, workspace_id)
        try:
            state3 = await budget_service.get_workspace_budget_snapshot(
                session, organisation_id, workspace_id
            )
        finally:
            await session.close()
        assert state3["remaining_tokens"] == 0
        budgets, periods = await _budget_rows(admin_engine, organisation_id)
        assert budgets == [(250_000, True)]
        assert periods == [(200_000, 20_000, 190_000)]
    finally:
        await _cleanup(admin_engine, [organisation_id], [user_id])
        await admin_engine.dispose()


@pytest.mark.asyncio
async def test_metrics_get_performs_no_flush_or_commit_and_changes_nothing() -> None:
    admin_url, app_url = _urls()
    admin_engine = create_async_engine(admin_url)
    user_id, organisation_id, workspace_id = await _seed_scope(admin_engine)
    await _seed_budget(admin_engine, organisation_id, workspace_id, limit=250_000)
    await _seed_period(
        admin_engine, organisation_id, workspace_id, limit=200_000, reserved=30_000, consumed=40_000
    )
    before = await _budget_rows(admin_engine, organisation_id)
    session = await _app_session(app_url, organisation_id, workspace_id)
    observed: list[str] = []
    event.listen(session.sync_session, "after_flush", lambda *_: observed.append("flush"))
    event.listen(session.sync_session, "after_commit", lambda *_: observed.append("commit"))
    context = RequestContext(
        user_id=user_id,
        organisation_id=organisation_id,
        workspace_id=workspace_id,
        organisation_role="owner",
        workspace_role="owner",
        permissions=frozenset({"agent.run.read"}),
    )
    try:
        result = await read_engineering_metrics(days=30, context=context, session=session)
    finally:
        await session.rollback()
        await session.close()
    assert observed == []
    assert result["budget"]["monthly_limit_tokens"] == 200_000
    assert await _budget_rows(admin_engine, organisation_id) == before
    await _cleanup(admin_engine, [organisation_id], [user_id])
    await admin_engine.dispose()


@pytest.mark.asyncio
async def test_snapshot_is_tenant_isolated_under_rls() -> None:
    admin_url, app_url = _urls()
    admin_engine = create_async_engine(admin_url)
    user_a, org_a, workspace_a = await _seed_scope(admin_engine)
    user_b, org_b, workspace_b = await _seed_scope(admin_engine)
    await _seed_budget(admin_engine, org_a, workspace_a, limit=300_000)
    await _seed_period(admin_engine, org_a, workspace_a, limit=300_000, reserved=1_000, consumed=2_000)
    await _seed_budget(admin_engine, org_b, workspace_b, limit=500_000)
    session = await _app_session(app_url, org_a, workspace_a)
    try:
        snapshot_a = await budget_service.get_workspace_budget_snapshot(session, org_a, workspace_a)
        snapshot_b = await budget_service.get_workspace_budget_snapshot(session, org_b, workspace_b)
    finally:
        await session.close()
    assert snapshot_a["monthly_limit_tokens"] == 300_000
    assert snapshot_a["reserved_tokens"] == 1_000
    # Tenant B is invisible to tenant A: the default is reported, never B's 500k limit.
    assert snapshot_b["monthly_limit_tokens"] == settings.default_monthly_token_budget
    assert snapshot_b["monthly_limit_tokens"] != 500_000
    await _cleanup(admin_engine, [org_a, org_b], [user_a, user_b])
    await admin_engine.dispose()


@pytest.mark.asyncio
async def test_snapshot_does_not_block_on_stateful_update_lock() -> None:
    admin_url, app_url = _urls()
    admin_engine = create_async_engine(admin_url)
    user_id, organisation_id, workspace_id = await _seed_scope(admin_engine)
    await _seed_budget(admin_engine, organisation_id, workspace_id, limit=250_000)
    await _seed_period(
        admin_engine, organisation_id, workspace_id, limit=250_000, reserved=1_000, consumed=0
    )
    writer = await _app_session(app_url, organisation_id, workspace_id)
    reader = await _app_session(app_url, organisation_id, workspace_id)
    try:
        await writer.execute(
            text(
                "UPDATE workspace_token_budget_periods SET reserved_tokens = reserved_tokens + 500 "
                "WHERE organisation_id = :org AND workspace_id = :ws"
            ),
            {"org": organisation_id, "ws": workspace_id},
        )  # holds the row lock until commit
        await reader.execute(text("SET LOCAL statement_timeout = '3000ms'"))
        started = time.monotonic()
        snapshot = await budget_service.get_workspace_budget_snapshot(
            reader, organisation_id, workspace_id
        )
        elapsed = time.monotonic() - started
        assert elapsed < 1.5, f"snapshot blocked behind the writer lock for {elapsed:.2f}s"
        assert snapshot["reserved_tokens"] == 1_000  # consistent pre-update snapshot
        await writer.commit()
        await reader.rollback()
        await reader.close()
        reader = await _app_session(app_url, organisation_id, workspace_id)
        after = await budget_service.get_workspace_budget_snapshot(reader, organisation_id, workspace_id)
        assert after["reserved_tokens"] == 1_500
    finally:
        await writer.close()
        await reader.close()
        await _cleanup(admin_engine, [organisation_id], [user_id])
        await admin_engine.dispose()


@pytest.mark.asyncio
async def test_stateful_budget_update_still_writes() -> None:
    admin_url, app_url = _urls()
    admin_engine = create_async_engine(admin_url)
    user_id, organisation_id, workspace_id = await _seed_scope(admin_engine)
    await _seed_budget(admin_engine, organisation_id, workspace_id, limit=100_000)
    session = await _app_session(app_url, organisation_id, workspace_id)
    try:
        updated = await budget_service.update_workspace_budget(
            session,
            organisation_id,
            workspace_id,
            enabled=True,
            monthly_limit_tokens=150_000,
        )
        await session.commit()
    finally:
        await session.close()
    assert updated["monthly_limit_tokens"] == 150_000
    budgets, periods = await _budget_rows(admin_engine, organisation_id)
    assert budgets == [(150_000, True)]
    assert len(periods) == 1
    await _cleanup(admin_engine, [organisation_id], [user_id])
    await admin_engine.dispose()


@pytest.mark.asyncio
async def test_duration_aggregate_is_computed_in_database() -> None:
    admin_url, app_url = _urls()
    admin_engine = create_async_engine(admin_url)
    user_id, organisation_id, workspace_id = await _seed_scope(admin_engine)
    objective_id, agent_id, task_id = uuid4(), uuid4(), uuid4()
    base = datetime.now(UTC) - timedelta(hours=1)
    async with admin_engine.begin() as connection:
        await connection.execute(
            text(
                "INSERT INTO objectives (id, organisation_id, workspace_id, created_by, title, status, priority) "
                "VALUES (:id, :org, :ws, :user, 'Metrics Objective', 'active', 'normal')"
            ),
            {"id": objective_id, "org": organisation_id, "ws": workspace_id, "user": user_id},
        )
        await connection.execute(
            text(
                "INSERT INTO agents (id, organisation_id, workspace_id, created_by, agent_key, name, status, "
                "execution_mode, capabilities, requested_tools, tool_grants) "
                "VALUES (:id, :org, :ws, :user, 'metrics-advisor', 'Metrics Advisor', 'active', 'advisory', "
                "json_build_array('research'), '[]'::json, '[]'::json)"
            ),
            {"id": agent_id, "org": organisation_id, "ws": workspace_id, "user": user_id},
        )
        await connection.execute(
            text(
                "INSERT INTO tasks (id, organisation_id, workspace_id, objective_id, created_by, assigned_agent_id, "
                "title, status, priority, position, dependencies) "
                "VALUES (:id, :org, :ws, :objective, :user, :agent, 'Metrics task', 'queued', 'normal', 0, '[]'::json)"
            ),
            {
                "id": task_id,
                "org": organisation_id,
                "ws": workspace_id,
                "objective": objective_id,
                "user": user_id,
                "agent": agent_id,
            },
        )
        runs = [
            ("succeeded", base, base + timedelta(seconds=2)),
            ("succeeded", base, base + timedelta(seconds=4)),
            ("failed", base + timedelta(seconds=5), base + timedelta(seconds=1)),  # negative: excluded
            ("running", base, None),  # incomplete: excluded
        ]
        for index, (status, started_at, completed_at) in enumerate(runs):
            await connection.execute(
                text(
                    "INSERT INTO agent_runs (id, organisation_id, workspace_id, task_id, agent_id, requested_by, "
                    "idempotency_key, status, input_payload, input_hash, hard_deadline_at, started_at, completed_at) "
                    "VALUES (:id, :org, :ws, :task, :agent, :user, :key, :status, '{}'::json, 'hash', "
                    ":deadline, :started, :completed)"
                ),
                {
                    "id": uuid4(),
                    "org": organisation_id,
                    "ws": workspace_id,
                    "task": task_id,
                    "agent": agent_id,
                    "user": user_id,
                    "key": f"metrics-run-{index}",
                    "status": status,
                    "deadline": base + timedelta(days=1),
                    "started": started_at,
                    "completed": completed_at,
                },
            )
    session = await _app_session(app_url, organisation_id, workspace_id)
    try:
        metrics = await get_engineering_metrics(session, organisation_id, workspace_id, days=30)
    finally:
        await session.rollback()
        await session.close()
    assert metrics["runs"]["average_duration_ms"] == 3000.0
    await _cleanup(admin_engine, [organisation_id], [user_id])
    await admin_engine.dispose()


@pytest.mark.asyncio
async def test_metrics_get_unauthenticated_returns_401() -> None:
    async with AsyncClient(
        transport=ASGITransport(app=create_app()), base_url="http://pentagon.test"
    ) as client:
        response = await client.get(f"{settings.api_prefix}/engineering/metrics")
    assert response.status_code == 401


@pytest.mark.asyncio
async def test_snapshot_explain_uses_indexes() -> None:
    admin_url, app_url = _urls()
    admin_engine = create_async_engine(admin_url)
    user_id, organisation_id, workspace_id = await _seed_scope(admin_engine)
    await _seed_budget(admin_engine, organisation_id, workspace_id, limit=250_000)
    await _seed_period(
        admin_engine, organisation_id, workspace_id, limit=250_000, reserved=1_000, consumed=2_000
    )
    session = await _app_session(app_url, organisation_id, workspace_id)
    try:
        statement = budget_service._workspace_budget_snapshot_statement(
            organisation_id, workspace_id, _month_start()
        )
        compiled = str(
            statement.compile(
                dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True}
            )
        )
        await session.execute(text("SET LOCAL enable_seqscan = off"))
        plan_rows = (
            await session.execute(text(f"EXPLAIN (ANALYZE, BUFFERS) {compiled}"))
        ).all()
        plan = "\n".join(str(row[0]) for row in plan_rows)
        assert "Seq Scan" not in plan, plan
        assert "Index" in plan, plan
        print(plan)
    finally:
        await session.rollback()
        await session.close()
        await _cleanup(admin_engine, [organisation_id], [user_id])
        await admin_engine.dispose()


@pytest.mark.asyncio
async def test_metrics_get_leaves_only_shared_read_locks() -> None:
    admin_url, app_url = _urls()
    admin_engine = create_async_engine(admin_url)
    user_id, organisation_id, workspace_id = await _seed_scope(admin_engine)
    await _seed_budget(admin_engine, organisation_id, workspace_id, limit=250_000)
    await _seed_period(
        admin_engine, organisation_id, workspace_id, limit=250_000, reserved=1_000, consumed=2_000
    )
    session = await _app_session(app_url, organisation_id, workspace_id)
    context = RequestContext(
        user_id=user_id,
        organisation_id=organisation_id,
        workspace_id=workspace_id,
        organisation_role="owner",
        workspace_role="owner",
        permissions=frozenset({"agent.run.read"}),
    )
    try:
        await read_engineering_metrics(days=30, context=context, session=session)
        pid = await session.scalar(text("SELECT pg_backend_pid()"))
        modes = (
            await session.execute(
                text(
                    "SELECT DISTINCT mode FROM pg_locks WHERE pid = :pid AND relation IN "
                    "(SELECT oid FROM pg_class WHERE relname IN "
                    "('workspace_token_budgets', 'workspace_token_budget_periods'))"
                ),
                {"pid": pid},
            )
        ).scalars().all()
        assert modes, "expected at least shared locks from the read"
        assert set(modes) <= {"AccessShareLock"}, modes
    finally:
        await session.rollback()
        await session.close()
        await _cleanup(admin_engine, [organisation_id], [user_id])
        await admin_engine.dispose()


@pytest.mark.asyncio
async def test_snapshot_database_failure_leaves_budget_rows_intact() -> None:
    admin_url, app_url = _urls()
    admin_engine = create_async_engine(admin_url)
    user_id, organisation_id, workspace_id = await _seed_scope(admin_engine)
    await _seed_budget(admin_engine, organisation_id, workspace_id, limit=250_000)
    before = await _budget_rows(admin_engine, organisation_id)
    session = await _app_session(app_url, organisation_id, workspace_id)
    pid = await session.scalar(text("SELECT pg_backend_pid()"))
    async with admin_engine.begin() as connection:
        await connection.execute(text("SELECT pg_terminate_backend(:pid)"), {"pid": pid})
    with pytest.raises(SQLAlchemyError):
        await budget_service.get_workspace_budget_snapshot(
            session, organisation_id, workspace_id
        )
    try:
        await session.close()
    except SQLAlchemyError:
        pass
    assert await _budget_rows(admin_engine, organisation_id) == before
    await _cleanup(admin_engine, [organisation_id], [user_id])
    await admin_engine.dispose()


@pytest.mark.skipif(
    os.getenv("PENTAGON_PERF_TESTS") != "1",
    reason="Set PENTAGON_PERF_TESTS=1 to run the scalability benchmark.",
)
@pytest.mark.asyncio
async def test_scalability_10_100_1000_agents() -> None:
    admin_url, app_url = _urls()
    admin_engine = create_async_engine(admin_url)
    user_id, organisation_id, workspace_id = await _seed_scope(admin_engine)
    objective_id = uuid4()
    async with admin_engine.begin() as connection:
        await connection.execute(
            text(
                "INSERT INTO objectives (id, organisation_id, workspace_id, created_by, title, status, priority) "
                "VALUES (:id, :org, :ws, :user, 'Scale Objective', 'active', 'normal')"
            ),
            {"id": objective_id, "org": organisation_id, "ws": workspace_id, "user": user_id},
        )
    try:
        seeded = 0
        for target in (10, 100, 1000):
            async with admin_engine.begin() as connection:
                await connection.execute(
                    text(
                        "INSERT INTO agents (id, organisation_id, workspace_id, created_by, agent_key, name, "
                        "status, execution_mode, capabilities, requested_tools, tool_grants) "
                        "SELECT gen_random_uuid(), :org, :ws, :user, 'perf-agent-' || g, 'Perf Agent ' || g, "
                        "'active', 'advisory', json_build_array('research'), '[]'::json, '[]'::json "
                        "FROM generate_series(CAST(:start AS integer), CAST(:stop AS integer)) AS g"
                    ),
                    {"org": organisation_id, "ws": workspace_id, "user": user_id,
                     "start": seeded + 1, "stop": target},
                )
                await connection.execute(
                    text(
                        "INSERT INTO tasks (id, organisation_id, workspace_id, objective_id, created_by, "
                        "assigned_agent_id, title, status, priority, position, dependencies) "
                        "SELECT gen_random_uuid(), :org, :ws, :obj, :user, a.id, 'Perf task ' || a.agent_key, "
                        "'queued', 'normal', 0, '[]'::json FROM agents a "
                        "WHERE a.organisation_id = :org AND a.workspace_id = :ws "
                        "AND a.agent_key LIKE 'perf-agent-%' "
                        "AND NOT EXISTS (SELECT 1 FROM tasks t WHERE t.assigned_agent_id = a.id)"
                    ),
                    {"org": organisation_id, "ws": workspace_id, "obj": objective_id, "user": user_id},
                )
                await connection.execute(
                    text(
                        "INSERT INTO agent_runs (id, organisation_id, workspace_id, task_id, agent_id, "
                        "requested_by, idempotency_key, status, input_payload, input_hash, hard_deadline_at, "
                        "started_at, completed_at) "
                        "SELECT gen_random_uuid(), :org, :ws, t.id, t.assigned_agent_id, :user, "
                        "'perf-' || t.id || '-' || k, 'succeeded', '{}'::json, 'hash', now() + interval '1 day', "
                        "now() - interval '10 minutes', now() - interval '5 minutes' "
                        "FROM tasks t CROSS JOIN generate_series(1, 2) AS k "
                        "WHERE t.organisation_id = :org AND t.workspace_id = :ws "
                        "AND NOT EXISTS (SELECT 1 FROM agent_runs r WHERE r.task_id = t.id "
                        "AND r.idempotency_key = 'perf-' || t.id || '-' || k)"
                    ),
                    {"org": organisation_id, "ws": workspace_id, "user": user_id},
                )
            seeded = target
            durations = []
            returned = 0
            for _ in range(3):
                session = await _app_session(app_url, organisation_id, workspace_id)
                started = time.monotonic()
                metrics = await get_engineering_metrics(
                    session, organisation_id, workspace_id, days=30
                )
                durations.append(time.monotonic() - started)
                returned = len(metrics["agents"])
                await session.rollback()
                await session.close()
            print(
                f"agents={target} runs={target * 2} metrics_min_ms={min(durations) * 1000:.1f} "
                f"metrics_max_ms={max(durations) * 1000:.1f} agents_returned={returned}"
            )
            assert returned == target
    finally:
        await _cleanup(admin_engine, [organisation_id], [user_id])
        await admin_engine.dispose()


@pytest.mark.asyncio
async def test_cancelled_metrics_request_leaves_no_writes() -> None:
    admin_url, app_url = _urls()
    admin_engine = create_async_engine(admin_url)
    user_id, organisation_id, workspace_id = await _seed_scope(admin_engine)
    await _seed_budget(admin_engine, organisation_id, workspace_id, limit=250_000)
    before = await _budget_rows(admin_engine, organisation_id)
    session = await _app_session(app_url, organisation_id, workspace_id)
    context = RequestContext(
        user_id=user_id,
        organisation_id=organisation_id,
        workspace_id=workspace_id,
        organisation_role="owner",
        workspace_role="owner",
        permissions=frozenset({"agent.run.read"}),
    )
    task = asyncio.create_task(
        read_engineering_metrics(days=30, context=context, session=session)
    )
    await asyncio.sleep(0)
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    await session.rollback()
    await session.close()
    assert await _budget_rows(admin_engine, organisation_id) == before
    await _cleanup(admin_engine, [organisation_id], [user_id])
    await admin_engine.dispose()


@pytest.mark.asyncio
async def test_metrics_get_authorisation_viewer_403_owner_200() -> None:
    admin_url, app_url = _urls()
    if not os.getenv("DATABASE_URL"):
        pytest.skip("Authorisation test requires DATABASE_URL for the application engine.")
    admin_engine = create_async_engine(admin_url)
    password = f"phase31-{uuid4().hex}-credential"
    viewer_id, owner_id, organisation_id, workspace_id = uuid4(), uuid4(), uuid4(), uuid4()
    suffix = uuid4().hex
    async with admin_engine.begin() as connection:
        for user_id, role in ((viewer_id, "viewer"), (owner_id, "owner")):
            await connection.execute(
                text(
                    "INSERT INTO users (id, email, display_name, password_hash, is_active) "
                    "VALUES (:id, :email, :name, :hash, true)"
                ),
                {"id": user_id, "email": f"{role}-{suffix}@example.test", "name": role.title(),
                 "hash": hash_password(password)},
            )
        await connection.execute(
            text(
                "INSERT INTO organisations (id, kind, legal_name, slug) "
                "VALUES (:id, 'company', 'Authz Org', :slug)"
            ),
            {"id": organisation_id, "slug": f"authz-{suffix}"},
        )
        await connection.execute(
            text(
                "INSERT INTO workspaces (id, organisation_id, name, slug) "
                "VALUES (:id, :org, 'Authz Workspace', :slug)"
            ),
            {"id": workspace_id, "org": organisation_id, "slug": f"authz-ws-{suffix}"},
        )
        for user_id, role in ((viewer_id, "viewer"), (owner_id, "owner")):
            await connection.execute(
                text(
                    "INSERT INTO organisation_memberships (id, organisation_id, user_id, role_key, status) "
                    "VALUES (:id, :org, :user, :role, 'active')"
                ),
                {"id": uuid4(), "org": organisation_id, "user": user_id, "role": role},
            )
            await connection.execute(
                text(
                    "INSERT INTO workspace_memberships (id, workspace_id, user_id, role_key, status) "
                    "VALUES (:id, :ws, :user, :role, 'active')"
                ),
                {"id": uuid4(), "ws": workspace_id, "user": user_id, "role": role},
            )
    try:
        async with AsyncClient(
            transport=ASGITransport(app=create_app()), base_url="http://pentagon.test"
        ) as client:
            async def token_for(email: str) -> str:
                login = await client.post(
                    "/api/v1/auth/token", json={"email": email, "password": password}
                )
                assert login.status_code == 200, login.text
                return login.json()["access_token"]

            scope = {"X-Organisation-ID": str(organisation_id), "X-Workspace-ID": str(workspace_id)}
            viewer = await client.get(
                f"{settings.api_prefix}/engineering/metrics",
                headers={**scope, "Authorization": f"Bearer {await token_for(f'viewer-{suffix}@example.test')}"},
            )
            owner = await client.get(
                f"{settings.api_prefix}/engineering/metrics",
                headers={**scope, "Authorization": f"Bearer {await token_for(f'owner-{suffix}@example.test')}"},
            )
        assert viewer.status_code == 403, viewer.text
        assert owner.status_code == 200, owner.text
    finally:
        await _cleanup(admin_engine, [organisation_id], [viewer_id, owner_id])
        await admin_engine.dispose()


@pytest.mark.asyncio
async def test_high_concurrency_snapshots_while_writer_updates() -> None:
    admin_url, app_url = _urls()
    admin_engine = create_async_engine(admin_url)
    user_id, organisation_id, workspace_id = await _seed_scope(admin_engine)
    await _seed_budget(admin_engine, organisation_id, workspace_id, limit=250_000)
    await _seed_period(
        admin_engine, organisation_id, workspace_id, limit=250_000, reserved=0, consumed=0
    )
    observed: set[int] = set()

    async def writer() -> None:
        session = await _app_session(app_url, organisation_id, workspace_id)
        try:
            for _ in range(20):
                await session.execute(
                    text(
                        "UPDATE workspace_token_budget_periods "
                        "SET reserved_tokens = reserved_tokens + 100 WHERE organisation_id = :org"
                    ),
                    {"org": organisation_id},
                )
                await asyncio.sleep(0.02)
            await session.commit()
        finally:
            await session.close()

    async def reader() -> None:
        session = await _app_session(app_url, organisation_id, workspace_id)
        try:
            await session.execute(text("SET LOCAL statement_timeout = '3000ms'"))
            for _ in range(10):
                snapshot = await budget_service.get_workspace_budget_snapshot(
                    session, organisation_id, workspace_id
                )
                observed.add(int(snapshot["reserved_tokens"]))
                await asyncio.sleep(0.005)
            await session.rollback()
        finally:
            await session.close()

    await asyncio.gather(writer(), *(reader() for _ in range(5)))
    assert observed == {0}, observed  # every reader saw one consistent pre-commit value
    session = await _app_session(app_url, organisation_id, workspace_id)
    try:
        final = await budget_service.get_workspace_budget_snapshot(
            session, organisation_id, workspace_id
        )
    finally:
        await session.rollback()
        await session.close()
    assert final["reserved_tokens"] == 2_000
    await _cleanup(admin_engine, [organisation_id], [user_id])
    await admin_engine.dispose()

