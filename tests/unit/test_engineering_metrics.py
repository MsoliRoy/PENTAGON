from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from pentagon.engineering.service import get_engineering_metrics
from pentagon.identity.models import Organisation, User, Workspace
from pentagon.runtime.models import AgentRun, ModelUsageEvent
from pentagon.work.models import Agent, Objective, Task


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
    assert metrics["agents"][0]["total_tokens"] == 150
    assert metrics["budget"]["enabled"] is True


@pytest.mark.asyncio
async def test_engineering_metrics_reject_unsupported_window(db_session) -> None:
    with pytest.raises(ValueError, match="7, 30 or 90"):
        await get_engineering_metrics(
            db_session,
            uuid4(),
            uuid4(),
            days=14,
        )
