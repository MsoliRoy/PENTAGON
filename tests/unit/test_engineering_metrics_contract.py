"""Contract and UTC-boundary tests for the engineering metrics response."""

from datetime import UTC, date, datetime
from uuid import uuid4

import pytest

from pentagon.api.app import create_app
from pentagon.core.config import settings
from pentagon.runtime import budget_service
from pentagon.runtime.models import WorkspaceTokenBudget, WorkspaceTokenBudgetPeriod

METRICS_PATH = f"{settings.api_prefix}/engineering/metrics"


def test_openapi_preserves_engineering_metrics_contract() -> None:
    schema = create_app().openapi()
    path = schema["paths"][METRICS_PATH]["get"]
    response_schema = path["responses"]["200"]["content"]["application/json"]["schema"]
    assert response_schema["$ref"].endswith("/EngineeringMetricsRead")

    budget = schema["components"]["schemas"]["WorkspaceTokenBudgetRead"]["properties"]
    assert set(budget) == {
        "enabled",
        "monthly_limit_tokens",
        "period_start",
        "reserved_tokens",
        "consumed_tokens",
        "remaining_tokens",
    }
    assert budget["enabled"]["type"] == "boolean"
    for field in ("monthly_limit_tokens", "reserved_tokens", "consumed_tokens", "remaining_tokens"):
        assert budget[field]["type"] == "integer"
    assert budget["period_start"]["format"] == "date"


@pytest.mark.asyncio
async def test_snapshot_uses_utc_month_boundaries(db_session) -> None:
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
            period_start=date(2026, 12, 1),
            monthly_limit_tokens=200_000,
            reserved_tokens=1_000,
            consumed_tokens=2_000,
        )
    )
    await db_session.flush()

    last_moment = datetime(2026, 12, 31, 23, 59, 59, tzinfo=UTC)
    before = await budget_service.get_workspace_budget_snapshot(
        db_session, organisation_id, workspace_id, now=last_moment
    )
    assert before["period_start"] == date(2026, 12, 1)
    assert before["reserved_tokens"] == 1_000

    new_year = datetime(2027, 1, 1, 0, 0, 1, tzinfo=UTC)
    after = await budget_service.get_workspace_budget_snapshot(
        db_session, organisation_id, workspace_id, now=new_year
    )
    assert after["period_start"] == date(2027, 1, 1)
    assert after["reserved_tokens"] == 0
    assert after["monthly_limit_tokens"] == 250_000  # budget limit until a January period exists
