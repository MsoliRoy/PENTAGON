"""Unit tests for the read-only workspace budget snapshot."""

from datetime import UTC, date, datetime
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from pentagon.core.config import settings
from pentagon.runtime import budget_service
from pentagon.runtime.models import WorkspaceTokenBudget, WorkspaceTokenBudgetPeriod

NOW = datetime(2026, 12, 22, 12, 0, tzinfo=UTC)
START = date(2026, 12, 1)


async def _counts(db_session) -> tuple[int, int]:
    budgets = await db_session.scalar(select(func.count()).select_from(WorkspaceTokenBudget))
    periods = await db_session.scalar(select(func.count()).select_from(WorkspaceTokenBudgetPeriod))
    return int(budgets or 0), int(periods or 0)


@pytest.mark.asyncio
async def test_snapshot_without_rows_returns_creation_defaults_without_writing(db_session) -> None:
    organisation_id, workspace_id = uuid4(), uuid4()

    snapshot = await budget_service.get_workspace_budget_snapshot(
        db_session, organisation_id, workspace_id, now=NOW
    )

    assert snapshot == {
        "enabled": True,
        "monthly_limit_tokens": settings.default_monthly_token_budget,
        "period_start": START,
        "reserved_tokens": 0,
        "consumed_tokens": 0,
        "remaining_tokens": settings.default_monthly_token_budget,
    }
    assert await _counts(db_session) == (0, 0)


@pytest.mark.asyncio
async def test_snapshot_budget_without_period_uses_budget_limit(db_session) -> None:
    organisation_id, workspace_id = uuid4(), uuid4()
    db_session.add(
        WorkspaceTokenBudget(
            organisation_id=organisation_id,
            workspace_id=workspace_id,
            monthly_limit_tokens=250_000,
            enabled=True,
        )
    )
    await db_session.flush()

    snapshot = await budget_service.get_workspace_budget_snapshot(
        db_session, organisation_id, workspace_id, now=NOW
    )

    assert snapshot["monthly_limit_tokens"] == 250_000
    assert snapshot["remaining_tokens"] == 250_000
    assert snapshot["period_start"] == START
    assert await _counts(db_session) == (1, 0)


@pytest.mark.asyncio
async def test_snapshot_with_period_reports_enforced_values(db_session) -> None:
    organisation_id, workspace_id = uuid4(), uuid4()
    db_session.add(
        WorkspaceTokenBudget(
            organisation_id=organisation_id,
            workspace_id=workspace_id,
            monthly_limit_tokens=250_000,
            enabled=True,
        )
    )
    db_session.add(
        WorkspaceTokenBudgetPeriod(
            organisation_id=organisation_id,
            workspace_id=workspace_id,
            period_start=START,
            monthly_limit_tokens=200_000,
            reserved_tokens=30_000,
            consumed_tokens=40_000,
        )
    )
    await db_session.flush()

    snapshot = await budget_service.get_workspace_budget_snapshot(
        db_session, organisation_id, workspace_id, now=NOW
    )

    assert snapshot == {
        "enabled": True,
        "monthly_limit_tokens": 200_000,
        "period_start": START,
        "reserved_tokens": 30_000,
        "consumed_tokens": 40_000,
        "remaining_tokens": 130_000,
    }


@pytest.mark.asyncio
async def test_snapshot_clamps_remaining_at_zero_and_respects_disabled(db_session) -> None:
    organisation_id, workspace_id = uuid4(), uuid4()
    db_session.add(
        WorkspaceTokenBudget(
            organisation_id=organisation_id,
            workspace_id=workspace_id,
            monthly_limit_tokens=200_000,
            enabled=False,
        )
    )
    db_session.add(
        WorkspaceTokenBudgetPeriod(
            organisation_id=organisation_id,
            workspace_id=workspace_id,
            period_start=START,
            monthly_limit_tokens=200_000,
            reserved_tokens=20_000,
            consumed_tokens=190_000,
        )
    )
    await db_session.flush()

    snapshot = await budget_service.get_workspace_budget_snapshot(
        db_session, organisation_id, workspace_id, now=NOW
    )

    assert snapshot["enabled"] is False
    assert snapshot["remaining_tokens"] == 0


@pytest.mark.asyncio
async def test_snapshot_ignores_periods_from_other_months(db_session) -> None:
    organisation_id, workspace_id = uuid4(), uuid4()
    db_session.add(
        WorkspaceTokenBudget(
            organisation_id=organisation_id,
            workspace_id=workspace_id,
            monthly_limit_tokens=250_000,
            enabled=True,
        )
    )
    db_session.add(
        WorkspaceTokenBudgetPeriod(
            organisation_id=organisation_id,
            workspace_id=workspace_id,
            period_start=date(2026, 11, 1),
            monthly_limit_tokens=999_000,
            reserved_tokens=111,
            consumed_tokens=222,
        )
    )
    await db_session.flush()

    snapshot = await budget_service.get_workspace_budget_snapshot(
        db_session, organisation_id, workspace_id, now=NOW
    )

    assert snapshot["monthly_limit_tokens"] == 250_000
    assert snapshot["reserved_tokens"] == 0
    assert snapshot["consumed_tokens"] == 0
