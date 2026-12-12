from uuid import uuid4

import pytest
from sqlalchemy import select

from pentagon.identity.models import Organisation, Workspace
from pentagon.runtime.budget_service import (
    TokenBudgetExceeded,
    get_workspace_budget,
    reserve_run_tokens,
    settle_run_tokens,
    update_workspace_budget,
)
from pentagon.runtime.models import RunTokenReservation


async def make_workspace(db_session):
    organisation = Organisation(kind="company", legal_name="Budget Test Org", slug=f"budget-{uuid4().hex}")
    db_session.add(organisation)
    await db_session.flush()
    workspace = Workspace(organisation_id=organisation.id, name="Budget Test Workspace", slug=f"workspace-{uuid4().hex}")
    db_session.add(workspace)
    await db_session.flush()
    return organisation.id, workspace.id


@pytest.mark.asyncio
async def test_budget_reserves_worst_case_and_blocks_over_limit(db_session) -> None:
    organisation_id, workspace_id = await make_workspace(db_session)
    await update_workspace_budget(db_session, organisation_id, workspace_id, enabled=True, monthly_limit_tokens=10000)
    first_run = uuid4()
    await reserve_run_tokens(
        db_session, organisation_id=organisation_id, workspace_id=workspace_id,
        run_id=first_run, payload_size_bytes=10, max_attempts=3,
    )
    snapshot = await get_workspace_budget(db_session, organisation_id, workspace_id)
    reserved = 3 * (10 + 2048 + 1024)
    assert snapshot["reserved_tokens"] == reserved
    assert snapshot["remaining_tokens"] == 10000 - reserved
    with pytest.raises(TokenBudgetExceeded):
        await reserve_run_tokens(
            db_session, organisation_id=organisation_id, workspace_id=workspace_id,
            run_id=uuid4(), payload_size_bytes=10, max_attempts=3,
        )


@pytest.mark.asyncio
async def test_success_settlement_releases_reservation_and_is_idempotent(db_session) -> None:
    organisation_id, workspace_id = await make_workspace(db_session)
    run_id = uuid4()
    await reserve_run_tokens(
        db_session, organisation_id=organisation_id, workspace_id=workspace_id,
        run_id=run_id, payload_size_bytes=50, max_attempts=3,
    )
    actual = 1200
    settled = await settle_run_tokens(db_session, run_id=run_id, attempt_count=2, actual_tokens=actual)
    snapshot = await get_workspace_budget(db_session, organisation_id, workspace_id)
    assert settled == (50 + 2048 + 1024) + actual
    assert snapshot["reserved_tokens"] == 0
    assert snapshot["consumed_tokens"] == settled
    assert await settle_run_tokens(db_session, run_id=run_id, attempt_count=2, actual_tokens=actual) == 0


@pytest.mark.asyncio
async def test_unstarted_run_releases_reservation_without_consumption(db_session) -> None:
    organisation_id, workspace_id = await make_workspace(db_session)
    run_id = uuid4()
    await reserve_run_tokens(
        db_session, organisation_id=organisation_id, workspace_id=workspace_id,
        run_id=run_id, payload_size_bytes=25, max_attempts=3,
    )
    await settle_run_tokens(db_session, run_id=run_id, attempt_count=0, release=True)
    snapshot = await get_workspace_budget(db_session, organisation_id, workspace_id)
    assert snapshot["reserved_tokens"] == 0
    assert snapshot["consumed_tokens"] == 0
    reservation = await db_session.scalar(select(RunTokenReservation).where(RunTokenReservation.run_id == run_id))
    assert reservation is not None and reservation.status == "released"


@pytest.mark.asyncio
async def test_terminal_failure_charges_attempt_allowance(db_session) -> None:
    organisation_id, workspace_id = await make_workspace(db_session)
    run_id = uuid4()
    await reserve_run_tokens(
        db_session, organisation_id=organisation_id, workspace_id=workspace_id,
        run_id=run_id, payload_size_bytes=25, max_attempts=3,
    )
    await settle_run_tokens(db_session, run_id=run_id, attempt_count=2)
    snapshot = await get_workspace_budget(db_session, organisation_id, workspace_id)
    assert snapshot["reserved_tokens"] == 0
    assert snapshot["consumed_tokens"] == 2 * (25 + 2048 + 1024)
