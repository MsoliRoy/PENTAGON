from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import Date, cast, extract, func, select
from sqlalchemy.ext.asyncio import AsyncSession

import pentagon.runtime.budget_service as budget_service
import pentagon.runtime.models as runtime_models
import pentagon.work.models as work_models

RUN_STATES = (
    "awaiting_approval",
    "queued",
    "claimed",
    "running",
    "succeeded",
    "failed",
    "cancelled",
)
MAX_AGENT_ROWS = 100
MAX_PROVIDER_MODEL_GROUPS = 50
MAX_USAGE_SOURCES = 20


def _percentage(numerator: int, denominator: int) -> float | None:
    if denominator <= 0:
        return None
    return round((numerator / denominator) * 100, 1)


def _duration_expression(session: AsyncSession):
    dialect = session.get_bind().dialect.name
    started_at = runtime_models.AgentRun.started_at
    completed_at = runtime_models.AgentRun.completed_at
    if dialect == "postgresql":
        return extract("epoch", completed_at - started_at) * 1000.0
    if dialect == "sqlite":
        return (func.julianday(completed_at) - func.julianday(started_at)) * 86_400_000.0
    raise RuntimeError(f"Unsupported engineering metrics database dialect: {dialect}")


def _utc_day_expression(session: AsyncSession):
    created_at = runtime_models.ModelUsageEvent.created_at
    if session.get_bind().dialect.name == "postgresql":
        return cast(func.timezone("UTC", created_at), Date)
    if session.get_bind().dialect.name == "sqlite":
        return func.date(created_at)
    raise RuntimeError(
        f"Unsupported engineering metrics database dialect: {session.get_bind().dialect.name}"
    )


async def get_engineering_metrics(
    session: AsyncSession,
    organisation_id: UUID,
    workspace_id: UUID,
    *,
    days: int = 30,
    now: datetime | None = None,
) -> dict[str, object]:
    if days not in {7, 30, 90}:
        raise ValueError("Engineering metrics window must be 7, 30 or 90 days.")

    current = now or datetime.now(UTC)
    since = current - timedelta(days=days)
    run_scope = (
        runtime_models.AgentRun.organisation_id == organisation_id,
        runtime_models.AgentRun.workspace_id == workspace_id,
        runtime_models.AgentRun.created_at >= since,
        runtime_models.AgentRun.created_at <= current,
    )

    status_rows = await session.execute(
        select(runtime_models.AgentRun.status, func.count(runtime_models.AgentRun.id))
        .where(*run_scope)
        .group_by(runtime_models.AgentRun.status)
    )
    run_counts = {str(state): int(count) for state, count in status_rows.all()}
    for state in RUN_STATES:
        run_counts.setdefault(state, 0)

    duration_ms = await session.scalar(
        select(func.avg(_duration_expression(session))).where(
            *run_scope,
            runtime_models.AgentRun.started_at.is_not(None),
            runtime_models.AgentRun.completed_at.is_not(None),
            runtime_models.AgentRun.status.in_(("succeeded", "failed", "cancelled")),
            runtime_models.AgentRun.completed_at >= runtime_models.AgentRun.started_at,
            runtime_models.AgentRun.completed_at <= current,
        )
    )
    average_duration = round(float(duration_ms), 1) if duration_ms is not None else None

    completed_attempts = run_counts["succeeded"] + run_counts["failed"]
    terminal = completed_attempts + run_counts["cancelled"]

    usage_scope = (
        runtime_models.ModelUsageEvent.organisation_id == organisation_id,
        runtime_models.ModelUsageEvent.workspace_id == workspace_id,
        runtime_models.ModelUsageEvent.created_at >= since,
        runtime_models.ModelUsageEvent.created_at <= current,
    )
    total_row = (
        await session.execute(
            select(
                func.count(runtime_models.ModelUsageEvent.id),
                func.coalesce(func.sum(runtime_models.ModelUsageEvent.prompt_tokens), 0),
                func.coalesce(func.sum(runtime_models.ModelUsageEvent.completion_tokens), 0),
                func.avg(runtime_models.ModelUsageEvent.latency_ms),
            ).where(*usage_scope)
        )
    ).one()
    usage_events = int(total_row[0] or 0)
    prompt_tokens = int(total_row[1] or 0)
    completion_tokens = int(total_row[2] or 0)
    average_latency = round(float(total_row[3]), 1) if total_row[3] is not None else None

    succeeded_runs_with_usage = await session.scalar(
        select(func.count(func.distinct(runtime_models.ModelUsageEvent.run_id)))
        .join(
            runtime_models.AgentRun,
            runtime_models.AgentRun.id == runtime_models.ModelUsageEvent.run_id,
        )
        .where(
            *usage_scope,
            *run_scope,
            runtime_models.AgentRun.status == "succeeded",
        )
    )

    grouped_models = (
        select(
            runtime_models.ModelUsageEvent.provider,
            runtime_models.ModelUsageEvent.model,
        )
        .where(*usage_scope)
        .group_by(runtime_models.ModelUsageEvent.provider, runtime_models.ModelUsageEvent.model)
    )
    provider_model_groups_total = int(
        await session.scalar(
            select(func.count()).select_from(grouped_models.subquery())
        )
        or 0
    )
    model_rows = await session.execute(
        select(
            runtime_models.ModelUsageEvent.provider,
            runtime_models.ModelUsageEvent.model,
            func.count(runtime_models.ModelUsageEvent.id),
            func.coalesce(func.sum(runtime_models.ModelUsageEvent.prompt_tokens), 0),
            func.coalesce(func.sum(runtime_models.ModelUsageEvent.completion_tokens), 0),
            func.avg(runtime_models.ModelUsageEvent.latency_ms),
        )
        .where(*usage_scope)
        .group_by(runtime_models.ModelUsageEvent.provider, runtime_models.ModelUsageEvent.model)
        .order_by(
            func.sum(
                runtime_models.ModelUsageEvent.prompt_tokens
                + runtime_models.ModelUsageEvent.completion_tokens
            ).desc(),
            runtime_models.ModelUsageEvent.provider,
            runtime_models.ModelUsageEvent.model,
        )
        .limit(MAX_PROVIDER_MODEL_GROUPS)
    )
    by_provider_model = []
    for provider, model, events, prompt, completion, latency in model_rows.all():
        prompt_value = int(prompt or 0)
        completion_value = int(completion or 0)
        by_provider_model.append(
            {
                "provider": provider,
                "model": model,
                "events": int(events),
                "prompt_tokens": prompt_value,
                "completion_tokens": completion_value,
                "total_tokens": prompt_value + completion_value,
                "average_latency_ms": round(float(latency), 1) if latency is not None else None,
            }
        )

    day_expression = _utc_day_expression(session)
    daily_rows = await session.execute(
        select(
            day_expression,
            func.count(runtime_models.ModelUsageEvent.id),
            func.coalesce(func.sum(runtime_models.ModelUsageEvent.prompt_tokens), 0),
            func.coalesce(func.sum(runtime_models.ModelUsageEvent.completion_tokens), 0),
        )
        .where(*usage_scope)
        .group_by(day_expression)
        .order_by(day_expression)
    )
    daily = []
    for day, events, prompt, completion in daily_rows.all():
        prompt_value = int(prompt or 0)
        completion_value = int(completion or 0)
        daily.append(
            {
                "day": day.isoformat() if hasattr(day, "isoformat") else str(day),
                "events": int(events),
                "prompt_tokens": prompt_value,
                "completion_tokens": completion_value,
                "total_tokens": prompt_value + completion_value,
            }
        )

    grouped_sources = (
        select(runtime_models.ModelUsageEvent.source)
        .where(*usage_scope)
        .group_by(runtime_models.ModelUsageEvent.source)
    )
    source_groups_total = int(
        await session.scalar(
            select(func.count()).select_from(grouped_sources.subquery())
        )
        or 0
    )
    source_rows = await session.execute(
        select(runtime_models.ModelUsageEvent.source, func.count(runtime_models.ModelUsageEvent.id))
        .where(*usage_scope)
        .group_by(runtime_models.ModelUsageEvent.source)
        .order_by(
            func.count(runtime_models.ModelUsageEvent.id).desc(),
            runtime_models.ModelUsageEvent.source,
        )
        .limit(MAX_USAGE_SOURCES)
    )
    sources = {str(source): int(count) for source, count in source_rows.all()}

    task_scope = (
        work_models.Task.organisation_id == organisation_id,
        work_models.Task.workspace_id == workspace_id,
    )
    task_rows = await session.execute(
        select(work_models.Task.status, func.count(work_models.Task.id))
        .where(*task_scope)
        .group_by(work_models.Task.status)
    )
    task_counts = {str(state): int(count) for state, count in task_rows.all()}
    for state in ("planned", "queued", "in_progress", "blocked", "completed", "cancelled"):
        task_counts.setdefault(state, 0)

    overdue_count = await session.scalar(
        select(func.count(work_models.Task.id)).where(
            *task_scope,
            work_models.Task.due_at.is_not(None),
            work_models.Task.due_at < current,
            work_models.Task.status.notin_(("completed", "cancelled")),
        )
    )
    completed_in_window = await session.scalar(
        select(func.count(work_models.Task.id)).where(
            *task_scope,
            work_models.Task.status == "completed",
            work_models.Task.updated_at >= since,
            work_models.Task.updated_at <= current,
        )
    )

    agents_registered = int(
        await session.scalar(
            select(func.count(work_models.Agent.id)).where(
                work_models.Agent.organisation_id == organisation_id,
                work_models.Agent.workspace_id == workspace_id,
            )
        )
        or 0
    )
    agents_active = int(
        await session.scalar(
            select(func.count(work_models.Agent.id)).where(
                work_models.Agent.organisation_id == organisation_id,
                work_models.Agent.workspace_id == workspace_id,
                work_models.Agent.status == "active",
            )
        )
        or 0
    )
    agent_rows = (
        await session.execute(
            select(work_models.Agent.id, work_models.Agent.name, work_models.Agent.status)
            .where(
                work_models.Agent.organisation_id == organisation_id,
                work_models.Agent.workspace_id == workspace_id,
            )
            .order_by(work_models.Agent.name, work_models.Agent.id)
            .limit(MAX_AGENT_ROWS)
        )
    ).all()
    agent_ids = [agent_id for agent_id, _, _ in agent_rows]

    agent_run_counts: dict[UUID, dict[str, int]] = {}
    agent_usage: dict[UUID, dict[str, int | float | None]] = {}
    if agent_ids:
        agent_run_rows = await session.execute(
            select(
                runtime_models.AgentRun.agent_id,
                runtime_models.AgentRun.status,
                func.count(runtime_models.AgentRun.id),
            )
            .where(*run_scope, runtime_models.AgentRun.agent_id.in_(agent_ids))
            .group_by(runtime_models.AgentRun.agent_id, runtime_models.AgentRun.status)
        )
        for agent_id, state, count in agent_run_rows.all():
            agent_run_counts.setdefault(agent_id, {})[str(state)] = int(count)

        agent_usage_rows = await session.execute(
            select(
                runtime_models.ModelUsageEvent.agent_id,
                func.coalesce(func.sum(runtime_models.ModelUsageEvent.prompt_tokens), 0),
                func.coalesce(func.sum(runtime_models.ModelUsageEvent.completion_tokens), 0),
                func.avg(runtime_models.ModelUsageEvent.latency_ms),
            )
            .where(*usage_scope, runtime_models.ModelUsageEvent.agent_id.in_(agent_ids))
            .group_by(runtime_models.ModelUsageEvent.agent_id)
        )
        for agent_id, prompt, completion, latency in agent_usage_rows.all():
            agent_usage[agent_id] = {
                "total_tokens": int(prompt or 0) + int(completion or 0),
                "average_latency_ms": round(float(latency), 1) if latency is not None else None,
            }

    agents = []
    for agent_id, name, agent_status in agent_rows:
        counts = agent_run_counts.get(agent_id, {})
        succeeded = counts.get("succeeded", 0)
        failed = counts.get("failed", 0)
        cancelled = counts.get("cancelled", 0)
        usage = agent_usage.get(agent_id, {})
        agents.append(
            {
                "agent_id": agent_id,
                "name": name,
                "status": agent_status,
                "runs": sum(counts.values()),
                "succeeded": succeeded,
                "failed": failed,
                "cancelled": cancelled,
                "terminal": succeeded + failed + cancelled,
                "total_tokens": usage.get("total_tokens", 0),
                "average_latency_ms": usage.get("average_latency_ms"),
                "success_rate_pct": _percentage(succeeded, succeeded + failed),
            }
        )

    budget = await budget_service.read_workspace_budget(
        session, organisation_id, workspace_id, now=current
    )

    return {
        "generated_at": current,
        "window_days": days,
        "runs": {
            "reporting_scope": "created_at_window",
            "total": sum(run_counts.values()),
            "awaiting_approval": run_counts["awaiting_approval"],
            "queued": run_counts["queued"],
            "claimed": run_counts["claimed"],
            "running": run_counts["running"],
            "succeeded": run_counts["succeeded"],
            "failed": run_counts["failed"],
            "cancelled": run_counts["cancelled"],
            "completed_attempts": completed_attempts,
            "terminal": terminal,
            "success_rate_excludes_cancelled": True,
            "success_rate_pct": _percentage(run_counts["succeeded"], completed_attempts),
            "average_duration_ms": average_duration,
        },
        "usage": {
            "reporting_scope": "created_at_window",
            "events": usage_events,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
            "average_latency_ms": average_latency,
            "telemetry_coverage_pct": _percentage(
                int(succeeded_runs_with_usage or 0), run_counts["succeeded"]
            ),
            "sources": sources,
            "source_groups_total": source_groups_total,
            "source_groups_returned": len(sources),
            "source_groups_truncated": source_groups_total > len(sources),
            "source_group_limit": MAX_USAGE_SOURCES,
            "by_provider_model": by_provider_model,
            "provider_model_groups_total": provider_model_groups_total,
            "provider_model_groups_returned": len(by_provider_model),
            "provider_model_groups_truncated": provider_model_groups_total > len(by_provider_model),
            "provider_model_group_limit": MAX_PROVIDER_MODEL_GROUPS,
            "daily": daily,
            "monetary_cost_status": "not_calculated_in_pentagon",
            "monetary_cost_authority": "Roy AI Platform / General Intelligence Index",
        },
        "tasks": {
            "reporting_scope": "workspace_lifetime",
            "total": sum(task_counts.values()),
            "planned": task_counts["planned"],
            "queued": task_counts["queued"],
            "in_progress": task_counts["in_progress"],
            "blocked": task_counts["blocked"],
            "completed": task_counts["completed"],
            "cancelled": task_counts["cancelled"],
            "overdue": int(overdue_count or 0),
            "completed_in_window": int(completed_in_window or 0),
            "completed_in_window_days": days,
            "completed_in_window_basis": "updated_at",
        },
        "agents_registered": agents_registered,
        "agents_active": agents_active,
        "agents_window_days": days,
        "agents_returned": len(agents),
        "agents_truncated": agents_registered > len(agents),
        "agent_list_limit": MAX_AGENT_ROWS,
        "agents": agents,
        "budget": budget,
    }
