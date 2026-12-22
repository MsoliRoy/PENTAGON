from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi.routing import APIRoute
from sqlalchemy import select

from pentagon.api.app import create_app
from pentagon.core.config import settings
from pentagon.engineering.schemas import EngineeringMetricsRead
from pentagon.engineering.service import get_engineering_metrics
from pentagon.identity.models import Organisation, User, Workspace
from pentagon.runtime.models import (
    AgentRun,
    ModelUsageEvent,
    WorkspaceTokenBudget,
    WorkspaceTokenBudgetPeriod,
)
from pentagon.work.models import Agent, Objective, Task


def _iter_api_route_paths(app) -> list[tuple[str, APIRoute]]:
    """Return (full_path, route) for APIRoutes, including FastAPI _IncludedRouter entries."""
    found: list[tuple[str, APIRoute]] = []
    for route in app.routes:
        if isinstance(route, APIRoute):
            found.append((route.path, route))
            continue
        if type(route).__name__ == "_IncludedRouter":
            prefix = getattr(getattr(route, "include_context", None), "prefix", "") or ""
            original = getattr(route, "original_router", None)
            for nested in getattr(original, "routes", []) or []:
                if isinstance(nested, APIRoute):
                    found.append((prefix + nested.path, nested))
    return found


def test_create_app_registers_engineering_metrics_route() -> None:
    app = create_app()
    expected_path = f"{settings.api_prefix}/engineering/metrics"
    engineering_routes = [
        route for path, route in _iter_api_route_paths(app) if path == expected_path
    ]

    assert len(engineering_routes) == 1
    route = engineering_routes[0]
    assert "GET" in (route.methods or set())
    assert route.endpoint.__module__ == "pentagon.engineering.router"
    assert route.endpoint.__name__ == "read_engineering_metrics"
    assert any(
        dependency.call
        and getattr(dependency.call, "__name__", "") == "dependency"
        for dependency in route.dependant.dependencies
    )


async def _make_workspace(db_session, user: User, suffix: str, now: datetime):
    organisation = Organisation(
        kind="company",
        legal_name=f"Metrics Organisation {suffix}",
        slug=f"metrics-org-{suffix}",
    )
    db_session.add(organisation)
    await db_session.flush()
    workspace = Workspace(
        organisation_id=organisation.id,
        name=f"Metrics Workspace {suffix}",
        slug=f"metrics-workspace-{suffix}",
    )
    db_session.add(workspace)
    await db_session.flush()
    objective = Objective(
        organisation_id=organisation.id,
        workspace_id=workspace.id,
        created_by=user.id,
        title=f"Metrics Objective {suffix}",
    )
    agent = Agent(
        organisation_id=organisation.id,
        workspace_id=workspace.id,
        created_by=user.id,
        agent_key=f"metrics-agent-{suffix}",
        name=f"Metrics Agent {suffix}",
        status="active",
        execution_mode="advisory",
    )
    db_session.add_all([objective, agent])
    await db_session.flush()
    task = Task(
        organisation_id=organisation.id,
        workspace_id=workspace.id,
        objective_id=objective.id,
        created_by=user.id,
        title=f"Metrics Task {suffix}",
        status="completed",
        updated_at=now,
    )
    db_session.add(task)
    await db_session.flush()
    return organisation, workspace, agent, task


@pytest.mark.asyncio
async def test_metrics_are_tenant_scoped_bounded_and_read_only(db_session) -> None:
    now = datetime.now(UTC)
    user = User(
        email=f"metrics-{uuid4().hex}@example.test",
        display_name="Metrics Test User",
        password_hash="not-used-in-this-test",
    )
    db_session.add(user)
    await db_session.flush()

    org_a, workspace_a, agent_a, task_a = await _make_workspace(db_session, user, "a", now)
    org_b, workspace_b, agent_b, task_b = await _make_workspace(db_session, user, "b", now)

    runs = {}
    for status in ("succeeded", "failed", "cancelled"):
        run = AgentRun(
            organisation_id=org_a.id,
            workspace_id=workspace_a.id,
            task_id=task_a.id,
            agent_id=agent_a.id,
            requested_by=user.id,
            idempotency_key=f"metrics-{status}",
            status=status,
            input_payload={},
            input_hash="a" * 64,
            attempt_count=1,
            max_attempts=3,
            max_runtime_seconds=900,
            hard_deadline_at=now + timedelta(hours=1),
            started_at=now - timedelta(minutes=5),
            completed_at=now - timedelta(minutes=4),
            created_at=now - timedelta(days=1),
            updated_at=now - timedelta(minutes=4),
        )
        db_session.add(run)
        runs[status] = run
    outside_window = AgentRun(
        organisation_id=org_a.id,
        workspace_id=workspace_a.id,
        task_id=task_a.id,
        agent_id=agent_a.id,
        requested_by=user.id,
        idempotency_key="metrics-outside-window",
        status="failed",
        input_payload={},
        input_hash="b" * 64,
        attempt_count=1,
        max_attempts=3,
        max_runtime_seconds=900,
        hard_deadline_at=now + timedelta(hours=1),
        started_at=now - timedelta(days=9),
        completed_at=now - timedelta(days=9) + timedelta(minutes=1),
        created_at=now - timedelta(days=8),
        updated_at=now - timedelta(days=8),
    )
    other_tenant_run = AgentRun(
        organisation_id=org_b.id,
        workspace_id=workspace_b.id,
        task_id=task_b.id,
        agent_id=agent_b.id,
        requested_by=user.id,
        idempotency_key="metrics-other-tenant",
        status="failed",
        input_payload={},
        input_hash="c" * 64,
        attempt_count=1,
        max_attempts=3,
        max_runtime_seconds=900,
        hard_deadline_at=now + timedelta(hours=1),
        started_at=now - timedelta(minutes=5),
        completed_at=now - timedelta(minutes=4),
        created_at=now - timedelta(days=1),
        updated_at=now - timedelta(minutes=4),
    )
    db_session.add_all([outside_window, other_tenant_run])
    await db_session.flush()

    db_session.add(
        ModelUsageEvent(
            organisation_id=org_a.id,
            workspace_id=workspace_a.id,
            run_id=runs["succeeded"].id,
            agent_id=agent_a.id,
            provider="roy-ai-gateway",
            model="qualified-model",
            prompt_tokens=100,
            completion_tokens=50,
            latency_ms=125,
            source="worker",
            created_at=now - timedelta(days=1),
        )
    )
    db_session.add(
        ModelUsageEvent(
            organisation_id=org_b.id,
            workspace_id=workspace_b.id,
            run_id=other_tenant_run.id,
            agent_id=agent_b.id,
            provider="other-provider",
            model="other-model",
            prompt_tokens=900,
            completion_tokens=900,
            latency_ms=900,
            source="worker",
            created_at=now - timedelta(days=1),
        )
    )
    await db_session.flush()

    metrics = await get_engineering_metrics(
        db_session,
        org_a.id,
        workspace_a.id,
        days=7,
        now=now,
    )

    assert metrics["runs"]["total"] == 3
    assert metrics["runs"]["succeeded"] == 1
    assert metrics["runs"]["failed"] == 1
    assert metrics["runs"]["cancelled"] == 1
    assert metrics["runs"]["completed_runs"] == 2
    assert metrics["runs"]["terminal"] == 3
    assert metrics["runs"]["success_rate_pct"] == 50.0
    assert metrics["usage"]["total_tokens"] == 150
    assert metrics["usage"]["events"] == 1
    assert metrics["usage"]["reporting_scope"] == "created_at_window"
    assert metrics["usage"]["by_provider_model"][0]["provider"] == "roy-ai-gateway"
    assert metrics["usage"]["source_groups_total"] == 1
    assert metrics["usage"]["source_group_limit"] == 20
    assert metrics["tasks"]["total"] == 1
    assert metrics["tasks"]["completed_in_window"] == 1
    assert metrics["tasks"]["reporting_scope"] == "workspace_lifetime"
    assert metrics["tasks"]["completed_in_window_basis"] == "updated_at"
    assert metrics["agents_registered"] == 1
    assert metrics["agents_returned"] == 1
    assert metrics["agents"][0]["runs"] == 3
    assert metrics["agents"][0]["cancelled"] == 1
    assert metrics["budget"]["monthly_limit_tokens"] == settings.default_monthly_token_budget
    assert metrics["budget"]["remaining_tokens"] == settings.default_monthly_token_budget
    assert metrics["agents_active"] == 1
    EngineeringMetricsRead.model_validate(metrics)

    # A metrics read must never provision or mutate the token-budget ledger.
    assert await db_session.scalar(
        select(WorkspaceTokenBudget).where(
            WorkspaceTokenBudget.organisation_id == org_a.id,
            WorkspaceTokenBudget.workspace_id == workspace_a.id,
        )
    ) is None
    assert await db_session.scalar(
        select(WorkspaceTokenBudgetPeriod).where(
            WorkspaceTokenBudgetPeriod.organisation_id == org_a.id,
            WorkspaceTokenBudgetPeriod.workspace_id == workspace_a.id,
        )
    ) is None


@pytest.mark.asyncio
async def test_engineering_metrics_aggregate_workspace_runs_usage_and_tasks(
    db_session,
) -> None:
    now = datetime.now(UTC)
    organisation = Organisation(
        kind="company",
        legal_name="Engineering Metrics Test",
        slug=f"engineering-{uuid4().hex}",
    )
    db_session.add(organisation)
    await db_session.flush()

    workspace = Workspace(
        organisation_id=organisation.id,
        name="Metrics Workspace",
        slug=f"metrics-{uuid4().hex}",
    )
    user = User(
        email=f"metrics-{uuid4().hex}@example.test",
        display_name="Metrics Test",
        password_hash="test-only-hash",
    )
    db_session.add_all([workspace, user])
    await db_session.flush()

    agent = Agent(
        organisation_id=organisation.id,
        workspace_id=workspace.id,
        created_by=user.id,
        agent_key="metrics-reviewer",
        name="Metrics Reviewer",
        version="1.0.0",
        status="active",
        execution_mode="advisory",
        capabilities=["review"],
        requested_tools=[],
        tool_grants=[],
    )
    objective = Objective(
        organisation_id=organisation.id,
        workspace_id=workspace.id,
        created_by=user.id,
        title="Metrics objective",
        status="active",
        priority="normal",
    )
    db_session.add_all([agent, objective])
    await db_session.flush()

    blocked_task = Task(
        organisation_id=organisation.id,
        workspace_id=workspace.id,
        objective_id=objective.id,
        created_by=user.id,
        title="Blocked task",
        status="blocked",
        priority="high",
        due_at=now - timedelta(days=1),
    )
    completed_task = Task(
        organisation_id=organisation.id,
        workspace_id=workspace.id,
        objective_id=objective.id,
        created_by=user.id,
        title="Completed task",
        status="completed",
        priority="normal",
        created_at=now - timedelta(days=2),
        updated_at=now - timedelta(hours=1),
    )
    db_session.add_all([blocked_task, completed_task])
    await db_session.flush()

    succeeded_run = AgentRun(
        organisation_id=organisation.id,
        workspace_id=workspace.id,
        task_id=completed_task.id,
        agent_id=agent.id,
        requested_by=user.id,
        idempotency_key=f"success-{uuid4().hex}",
        status="succeeded",
        input_payload={},
        input_hash="a" * 64,
        hard_deadline_at=now + timedelta(minutes=10),
        started_at=now - timedelta(seconds=3),
        completed_at=now,
        created_at=now - timedelta(minutes=1),
    )
    failed_run = AgentRun(
        organisation_id=organisation.id,
        workspace_id=workspace.id,
        task_id=blocked_task.id,
        agent_id=agent.id,
        requested_by=user.id,
        idempotency_key=f"failed-{uuid4().hex}",
        status="failed",
        input_payload={},
        input_hash="b" * 64,
        hard_deadline_at=now + timedelta(minutes=10),
        started_at=now - timedelta(seconds=2),
        completed_at=now,
        created_at=now - timedelta(minutes=2),
    )
    old_run = AgentRun(
        organisation_id=organisation.id,
        workspace_id=workspace.id,
        task_id=blocked_task.id,
        agent_id=agent.id,
        requested_by=user.id,
        idempotency_key=f"old-{uuid4().hex}",
        status="succeeded",
        input_payload={},
        input_hash="c" * 64,
        hard_deadline_at=now - timedelta(days=2),
        started_at=now - timedelta(days=9, seconds=2),
        completed_at=now - timedelta(days=9),
        created_at=now - timedelta(days=9),
    )
    db_session.add_all([succeeded_run, failed_run, old_run])
    await db_session.flush()

    usage = ModelUsageEvent(
        organisation_id=organisation.id,
        workspace_id=workspace.id,
        run_id=succeeded_run.id,
        agent_id=agent.id,
        provider="local",
        model="advisory-test",
        prompt_tokens=100,
        completion_tokens=50,
        latency_ms=400,
        source="worker_reported",
        created_at=now,
    )
    failed_usage = ModelUsageEvent(
        organisation_id=organisation.id,
        workspace_id=workspace.id,
        run_id=failed_run.id,
        agent_id=agent.id,
        provider="local",
        model="advisory-test",
        prompt_tokens=25,
        completion_tokens=25,
        latency_ms=300,
        source="worker_reported",
        created_at=now,
    )
    old_usage = ModelUsageEvent(
        organisation_id=organisation.id,
        workspace_id=workspace.id,
        run_id=old_run.id,
        agent_id=agent.id,
        provider="local",
        model="advisory-test",
        prompt_tokens=900,
        completion_tokens=100,
        latency_ms=800,
        source="worker_reported",
        created_at=now - timedelta(days=9),
    )
    db_session.add_all([usage, failed_usage, old_usage])
    await db_session.flush()

    metrics = await get_engineering_metrics(
        db_session,
        organisation.id,
        workspace.id,
        days=7,
        now=now,
    )

    assert metrics["runs"]["total"] == 2
    assert metrics["runs"]["succeeded"] == 1
    assert metrics["runs"]["failed"] == 1
    assert metrics["runs"]["success_rate_pct"] == 50.0
    assert metrics["usage"]["events"] == 2
    assert metrics["usage"]["prompt_tokens"] == 125
    assert metrics["usage"]["completion_tokens"] == 75
    assert metrics["usage"]["total_tokens"] == 200
    # Failed-run telemetry contributes to usage totals, not successful-run coverage.
    assert metrics["usage"]["telemetry_coverage_pct"] == 100.0
    assert metrics["usage"]["monetary_cost_status"] == "not_calculated_in_pentagon"
    assert metrics["tasks"]["blocked"] == 1
    assert metrics["tasks"]["overdue"] == 1
    assert metrics["tasks"]["completed_in_window"] == 1
    assert metrics["agents_registered"] == 1
    assert metrics["agents_active"] == 1
    assert metrics["agents"][0]["runs"] == 2
    assert metrics["agents"][0]["total_tokens"] == 200
    assert metrics["budget"]["enabled"] is True
