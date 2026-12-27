from __future__ import annotations

from calendar import monthrange
from datetime import UTC, date, datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy import Select, and_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.core.config import settings
from pentagon.runtime.models import (
    RunTokenReservation,
    WorkspaceTokenBudget,
    WorkspaceTokenBudgetPeriod,
)

PROMPT_OVERHEAD_TOKEN_UNITS = 2048
DEFAULT_MAX_ATTEMPTS = 3


class TokenBudgetExceeded(Exception):
    def __init__(self, retry_after_seconds: int) -> None:
        self.retry_after_seconds = max(60, retry_after_seconds)


def _insert(session: AsyncSession, model: Any) -> Any:
    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        return pg_insert(model)
    if dialect == "sqlite":
        return sqlite_insert(model)
    raise RuntimeError(f"Unsupported token budget database dialect: {dialect}")


def _period_start(now: datetime) -> date:
    return date(now.year, now.month, 1)


def _seconds_until_next_month(now: datetime) -> int:
    last_day = monthrange(now.year, now.month)[1]
    month_end = datetime(now.year, now.month, last_day, 23, 59, 59, tzinfo=UTC)
    return max(60, int((month_end - now).total_seconds()) + 1)


async def _ensure_budget(session: AsyncSession, organisation_id: UUID, workspace_id: UUID) -> WorkspaceTokenBudget:
    await session.execute(
        _insert(session, WorkspaceTokenBudget)
        .values(
            organisation_id=organisation_id,
            workspace_id=workspace_id,
            monthly_limit_tokens=settings.default_monthly_token_budget,
            enabled=True,
        )
        .on_conflict_do_nothing(
            index_elements=[WorkspaceTokenBudget.organisation_id, WorkspaceTokenBudget.workspace_id]
        )
    )
    budget = await session.scalar(
        select(WorkspaceTokenBudget)
        .where(
            WorkspaceTokenBudget.organisation_id == organisation_id,
            WorkspaceTokenBudget.workspace_id == workspace_id,
        )
        .with_for_update()
    )
    if budget is None:
        raise RuntimeError("Workspace token budget could not be initialized.")
    return budget


async def _ensure_period(session: AsyncSession, budget: WorkspaceTokenBudget, *, now: datetime) -> WorkspaceTokenBudgetPeriod:
    start = _period_start(now)
    await session.execute(
        _insert(session, WorkspaceTokenBudgetPeriod)
        .values(
            organisation_id=budget.organisation_id,
            workspace_id=budget.workspace_id,
            period_start=start,
            monthly_limit_tokens=budget.monthly_limit_tokens,
            reserved_tokens=0,
            consumed_tokens=0,
        )
        .on_conflict_do_nothing(
            index_elements=[
                WorkspaceTokenBudgetPeriod.organisation_id,
                WorkspaceTokenBudgetPeriod.workspace_id,
                WorkspaceTokenBudgetPeriod.period_start,
            ]
        )
    )
    period = await session.scalar(
        select(WorkspaceTokenBudgetPeriod)
        .where(
            WorkspaceTokenBudgetPeriod.organisation_id == budget.organisation_id,
            WorkspaceTokenBudgetPeriod.workspace_id == budget.workspace_id,
            WorkspaceTokenBudgetPeriod.period_start == start,
        )
        .with_for_update()
    )
    if period is None:
        raise RuntimeError("Workspace token budget period could not be initialized.")
    if period.monthly_limit_tokens != budget.monthly_limit_tokens:
        period.monthly_limit_tokens = budget.monthly_limit_tokens
    return period


def _workspace_budget_snapshot_statement(
    organisation_id: UUID, workspace_id: UUID, start: date
) -> Select[bool, int, date | None, int | None, int | None, int | None]:
    """The single read-only SELECT behind get_workspace_budget_snapshot."""
    period_scope = (
        WorkspaceTokenBudgetPeriod.organisation_id == WorkspaceTokenBudget.organisation_id,
        WorkspaceTokenBudgetPeriod.workspace_id == WorkspaceTokenBudget.workspace_id,
        WorkspaceTokenBudgetPeriod.period_start == start,
    )
    # The OUTER JOIN makes the period columns nullable at runtime; the
    # declared Select type records that nullability for callers.
    return cast(
        "Select[bool, int, date | None, int | None, int | None, int | None]",
        select(
            WorkspaceTokenBudget.enabled,
            WorkspaceTokenBudget.monthly_limit_tokens,
            WorkspaceTokenBudgetPeriod.period_start,
            WorkspaceTokenBudgetPeriod.monthly_limit_tokens,
            WorkspaceTokenBudgetPeriod.reserved_tokens,
            WorkspaceTokenBudgetPeriod.consumed_tokens,
        )
        .select_from(WorkspaceTokenBudget)
        .outerjoin(WorkspaceTokenBudgetPeriod, and_(*period_scope))
        .where(
            WorkspaceTokenBudget.organisation_id == organisation_id,
            WorkspaceTokenBudget.workspace_id == workspace_id,
        ),
    )


async def get_workspace_budget_snapshot(
    session: AsyncSession,
    organisation_id: UUID,
    workspace_id: UUID,
    *,
    now: datetime | None = None,
) -> dict[str, object]:
    """Read the current workspace budget without creating, locking or updating rows.

    A single SELECT over the budget and its current period keeps every reported
    value consistent and never blocks on the row locks held by reservation work.
    """
    current = now or datetime.now(UTC)
    start = _period_start(current)
    row = (
        await session.execute(
            _workspace_budget_snapshot_statement(organisation_id, workspace_id, start)
        )
    ).first()
    if row is None:
        limit = settings.default_monthly_token_budget
        return {
            "enabled": True,
            "monthly_limit_tokens": limit,
            "period_start": start,
            "reserved_tokens": 0,
            "consumed_tokens": 0,
            "remaining_tokens": limit,
        }
    enabled, budget_limit, period_start, period_limit, reserved, consumed = row
    limit = int(period_limit if period_limit is not None else budget_limit)
    reserved_tokens = int(reserved or 0)
    consumed_tokens = int(consumed or 0)
    return {
        "enabled": bool(enabled),
        "monthly_limit_tokens": limit,
        "period_start": period_start or start,
        "reserved_tokens": reserved_tokens,
        "consumed_tokens": consumed_tokens,
        "remaining_tokens": max(0, limit - consumed_tokens - reserved_tokens),
    }


async def get_workspace_budget(session: AsyncSession, organisation_id: UUID, workspace_id: UUID, *, now: datetime | None = None) -> dict[str, object]:
    current = now or datetime.now(UTC)
    budget = await _ensure_budget(session, organisation_id, workspace_id)
    period = await _ensure_period(session, budget, now=current)
    return {
        "enabled": budget.enabled,
        "monthly_limit_tokens": period.monthly_limit_tokens,
        "period_start": period.period_start,
        "reserved_tokens": period.reserved_tokens,
        "consumed_tokens": period.consumed_tokens,
        "remaining_tokens": max(0, period.monthly_limit_tokens - period.consumed_tokens - period.reserved_tokens),
    }


async def update_workspace_budget(
    session: AsyncSession,
    organisation_id: UUID,
    workspace_id: UUID,
    *,
    enabled: bool,
    monthly_limit_tokens: int,
    now: datetime | None = None,
) -> dict[str, object]:
    current = now or datetime.now(UTC)
    budget = await _ensure_budget(session, organisation_id, workspace_id)
    period = await _ensure_period(session, budget, now=current)
    if monthly_limit_tokens < period.consumed_tokens + period.reserved_tokens:
        raise ValueError("The new monthly token limit cannot be lower than tokens already consumed plus reserved.")
    budget.enabled = enabled
    budget.monthly_limit_tokens = monthly_limit_tokens
    budget.updated_at = current
    period.monthly_limit_tokens = monthly_limit_tokens
    period.updated_at = current
    return await get_workspace_budget(session, organisation_id, workspace_id, now=current)


async def reserve_run_tokens(
    session: AsyncSession,
    *,
    organisation_id: UUID,
    workspace_id: UUID,
    run_id: UUID,
    payload_size_bytes: int,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    now: datetime | None = None,
) -> RunTokenReservation:
    current = now or datetime.now(UTC)
    existing = await session.scalar(
        select(RunTokenReservation).where(RunTokenReservation.run_id == run_id).with_for_update()
    )
    if existing is not None:
        return existing
    budget = await _ensure_budget(session, organisation_id, workspace_id)
    period = await _ensure_period(session, budget, now=current)
    # Byte-count allowance is conservative; exact model tokenization is provider-specific.
    per_attempt = max(0, payload_size_bytes) + PROMPT_OVERHEAD_TOKEN_UNITS + settings.max_output_tokens
    total_reserved = per_attempt * max_attempts
    available = period.monthly_limit_tokens - period.consumed_tokens - period.reserved_tokens
    if budget.enabled and total_reserved > available:
        raise TokenBudgetExceeded(_seconds_until_next_month(current))
    reservation = RunTokenReservation(
        organisation_id=organisation_id,
        workspace_id=workspace_id,
        run_id=run_id,
        period_id=period.id,
        reserved_tokens=total_reserved,
        per_attempt_tokens=per_attempt,
        status="reserved",
    )
    period.reserved_tokens += total_reserved
    session.add(reservation)
    await session.flush()
    return reservation


async def settle_run_tokens(
    session: AsyncSession,
    *,
    run_id: UUID,
    attempt_count: int,
    actual_tokens: int | None = None,
    release: bool = False,
    now: datetime | None = None,
) -> int:
    current = now or datetime.now(UTC)
    reservation = await session.scalar(
        select(RunTokenReservation).where(RunTokenReservation.run_id == run_id).with_for_update()
    )
    if reservation is None or reservation.status != "reserved":
        return 0
    period = await session.scalar(
        select(WorkspaceTokenBudgetPeriod).where(
            WorkspaceTokenBudgetPeriod.id == reservation.period_id
        ).with_for_update()
    )
    if period is None:
        raise RuntimeError("The token budget period for this run is missing.")
    if release:
        settled = 0
        reservation.status = "released"
    elif actual_tokens is not None:
        settled = max(0, attempt_count - 1) * reservation.per_attempt_tokens + max(0, actual_tokens)
        reservation.status = "settled"
    else:
        settled = max(0, attempt_count) * reservation.per_attempt_tokens
        reservation.status = "settled"
    period.reserved_tokens = max(0, period.reserved_tokens - reservation.reserved_tokens)
    period.consumed_tokens += settled
    reservation.settled_tokens = settled
    reservation.settled_at = current
    await session.flush()
    return settled
