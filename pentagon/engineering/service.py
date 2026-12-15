from __future__ import annotations

from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.runtime.budget_service import get_workspace_budget
from pentagon.runtime.models import AgentRun, ModelUsageEvent
from pentagon.work.models import Agent, Task


RUN_STATES = (
    "awaiting_approval", "queued", "claimed", "running",
    "succeeded", "failed", "cancelled",
)


def _percentage(numerator: int, denominator: int) -> float | None:
    if denominator <= 0:
        return None
    return round((numerator / denominator) * 100, 1)


def _average(values: list[float]) -> float | None:
    if not values:
        return None
    return round(sum(values) / len(values), 1)


async def get_engineering_metrics(
    session: AsyncSession,
    organisation_id: UUID,
    workspace_id: UUID,
    *,
    days: int = 30,
    now: datetime | None = None,
) -> dict[str, Any]:
    if days not in {7, 30, 90}:
        raise ValueError("Engineering metrics window must be 7, 30 or 90 days.")

    current = now or datetime.now(UTC)
    since = current - timedelta(days=days)
    run_scope = (
        AgentRun.organisation_id == organisation_id,
        AgentRun.workspace_id == workspace_id,
        AgentRun.created_at >= since,
    )

    status_rows = await session.execute(
        select(AgentRun.status, func.count(AgentRun.id))
        .where(*run_scope)
        .group_by(AgentRun.status)
    )
    run_counts = {str(state): int(count) for state, count in status_rows.all()}
    for state in RUN_STATES:
        run_counts.setdefault(state, 0)

    duration_rows = await session.execute(
        select(AgentRun.started_at, AgentRun.completed_at).where(
            *run_scope,
            AgentRun.started_at.is_not(None),
            AgentRun.completed_at.is_not(None),
        )
    )
    durations_ms = []
    for started_at, completed_at in duration_rows.all():
        duration = (completed_at - started_at).total_seconds() * 1000
        if duration >= 0:
            durations_ms.append(duration)

    terminal = run_counts["succeeded"] + run_counts["failed"] + run_counts["cancelled"]
    completed_attempts = run_counts["succeeded"] + run_counts["failed"]

    usage_scope = (
        ModelUsageEvent.organisation_id == organisation_id,
        ModelUsageEvent.workspace_id == workspace_id,
        ModelUsageEvent.created_at >= since,
    )
    total_row = (
        await session.execute(
            select(
                func.count(ModelUsageEvent.id),
                func.coalesce(func.sum(ModelUsageEvent.prompt_tokens), 0),
                func.coalesce(func.sum(ModelUsageEvent.completion_tokens), 0),
                func.avg(ModelUsageEvent.latency_ms),
            ).where(*usage_scope)
        )
    ).one()
    usage_events = int(total_row[0] or 0)
    prompt_tokens = int(total_row[1] or 0)
    completion_tokens = int(total_row[2] or 0)
    average_latency = round(float(total_row[3]), 1) if total_row[3] is not None else None

    model_rows = await session.execute(
        select(
            ModelUsageEvent.provider,
            ModelUsageEvent.model,
            func.count(ModelUsageEvent.id),
            func.coalesce(func.sum(ModelUsageEvent.prompt_tokens), 0),
            func.coalesce(func.sum(ModelUsageEvent.completion_tokens), 0),
            func.avg(ModelUsageEvent.latency_ms),
        )
        .where(*usage_scope)
        .group_by(ModelUsageEvent.provider, ModelUsageEvent.model)
        .order_by(
            func.sum(
                ModelUsageEvent.prompt_tokens + ModelUsageEvent.completion_tokens
            ).desc()
        )
    )
    by_provider_model = []
    for provider, model, events, prompt, completion, latency in model_rows.all():
        prompt_value = int(prompt or 0)
        completion_value = int(completion or 0)
        by_provider_model.append({
            "provider": provider,
            "model": model,
            "events": int(events),
            "prompt_tokens": prompt_value,
            "completion_tokens": completion_value,
            "total_tokens": prompt_value + completion_value,
            "average_latency_ms": round(float(latency), 1) if latency is not None else None,
        })

    day_expression = func.date(ModelUsageEvent.created_at)
    daily_rows = await session.execute(
        select(
            day_expression,
            func.count(ModelUsageEvent.id),
            func.coalesce(func.sum(ModelUsageEvent.prompt_tokens), 0),
            func.coalesce(func.sum(ModelUsageEvent.completion_tokens), 0),
        )
        .where(*usage_scope)
        .group_by(day_expression)
        .order_by(day_expression)
    )
    daily = []
    for day, events, prompt, completion in daily_rows.all():
        prompt_value = int(prompt or 0)
        completion_value = int(completion or 0)
        daily.append({
            "day": day.isoformat() if hasattr(day, "isoformat") else str(day),
            "events": int(events),
            "prompt_tokens": prompt_value,
            "completion_tokens": completion_value,
            "total_tokens": prompt_value + completion_value,
        })

    source_rows = await session.execute(
        select(ModelUsageEvent.source, func.count(ModelUsageEvent.id))
        .where(*usage_scope)
        .group_by(ModelUsageEvent.source)
    )
    sources = {str(source): int(count) for source, count in source_rows.all()}

    task_rows = await session.execute(
        select(Task.status, func.count(Task.id))
        .where(
            Task.organisation_id == organisation_id,
            Task.workspace_id == workspace_id,
        )
        .group_by(Task.status)
    )
    task_counts = {str(state): int(count) for state, count in task_rows.all()}
    for state in ("planned", "queued", "in_progress", "blocked", "completed", "cancelled"):
        task_counts.setdefault(state, 0)

    overdue_count = await session.scalar(
        select(func.count(Task.id)).where(
            Task.organisation_id == organisation_id,
            Task.workspace_id == workspace_id,
            Task.due_at.is_not(None),
            Task.due_at < current,
            Task.status.notin_(("completed", "cancelled")),
        )
    )
    completed_in_window = await session.scalar(
        select(func.count(Task.id)).where(
            Task.organisation_id == organisation_id,
            Task.workspace_id == workspace_id,
            Task.status == "completed",
            Task.updated_at >= since,
        )
    )

    agent_rows = (
        await session.execute(
            select(Agent.id, Agent.name, Agent.status)
            .where(
                Agent.organisation_id == organisation_id,
                Agent.workspace_id == workspace_id,
            )
            .order_by(Agent.name)
        )
    ).all()

    agent_run_rows = await session.execute(
        select(AgentRun.agent_id, AgentRun.status, func.count(AgentRun.id))
        .where(*run_scope)
        .group_by(AgentRun.agent_id, AgentRun.status)
    )
    agent_run_counts: dict[UUID, dict[str, int]] = defaultdict(dict)
    for agent_id, state, count in agent_run_rows.all():
        agent_run_counts[agent_id][str(state)] = int(count)

    agent_usage_rows = await session.execute(
        select(
            ModelUsageEvent.agent_id,
            func.coalesce(func.sum(ModelUsageEvent.prompt_tokens), 0),
            func.coalesce(func.sum(ModelUsageEvent.completion_tokens), 0),
            func.avg(ModelUsageEvent.latency_ms),
        )
        .where(*usage_scope)
        .group_by(ModelUsageEvent.agent_id)
    )
    agent_usage: dict[UUID, dict[str, Any]] = {}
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
        usage = agent_usage.get(agent_id, {})
        agents.append({
            "agent_id": agent_id,
            "name": name,
            "status": agent_status,
            "runs": sum(counts.values()),
            "succeeded": succeeded,
            "failed": failed,
            "total_tokens": usage.get("total_tokens", 0),
            "average_latency_ms": usage.get("average_latency_ms"),
            "success_rate_pct": _percentage(succeeded, succeeded + failed),
        })

    budget = await get_workspace_budget(session, organisation_id, workspace_id, now=current)

    return {
        "generated_at": current,
        "window_days": days,
        "runs": {
            "total": sum(run_counts.values()),
            "awaiting_approval": run_counts["awaiting_approval"],
            "queued": run_counts["queued"],
            "claimed": run_counts["claimed"],
            "running": run_counts["running"],
            "succeeded": run_counts["succeeded"],
            "failed": run_counts["failed"],
            "cancelled": run_counts["cancelled"],
            "terminal": terminal,
            "success_rate_pct": _percentage(run_counts["succeeded"], completed_attempts),
            "average_duration_ms": _average(durations_ms),
        },
        "usage": {
            "events": usage_events,
            "prompt_tokens": prompt_tokens,
            "completion_tokens": completion_tokens,
            "total_tokens": prompt_tokens + completion_tokens,
            "average_latency_ms": average_latency,
            "telemetry_coverage_pct": _percentage(usage_events, run_counts["succeeded"]),
            "sources": sources,
            "by_provider_model": by_provider_model,
            "daily": daily,
            "monetary_cost_status": "not_calculated_in_pentagon",
            "monetary_cost_authority": "Roy AI Platform / General Intelligence Index",
        },
        "tasks": {
            "total": sum(task_counts.values()),
            "planned": task_counts["planned"],
            "queued": task_counts["queued"],
            "in_progress": task_counts["in_progress"],
            "blocked": task_counts["blocked"],
            "completed": task_counts["completed"],
            "cancelled": task_counts["cancelled"],
            "overdue": int(overdue_count or 0),
            "completed_in_window": int(completed_in_window or 0),
        },
        "agents_registered": len(agent_rows),
        "agents_active": sum(1 for _, _, state in agent_rows if state == "active"),
        "agents": agents,
        "budget": budget,
    }
