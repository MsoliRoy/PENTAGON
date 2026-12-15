from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select

from pentagon.identity.auth_throttle import (
    LOGIN_LOCKOUT,
    MAX_LOGIN_ATTEMPTS,
    clear_login_attempts,
    reserve_login_attempt,
)
from pentagon.identity.models import AuthLoginAttempt


@pytest.mark.asyncio
async def test_login_throttle_locks_on_configured_attempt_limit(db_session) -> None:
    start = datetime(2026, 12, 12, 10, 0, tzinfo=UTC)
    email = "executive@example.test"

    # Attempts 1..(N-1) are allowed.
    for attempt in range(MAX_LOGIN_ATTEMPTS - 1):
        result = await reserve_login_attempt(
            db_session,
            email,
            now=start + timedelta(seconds=attempt),
        )
        assert result.allowed is True, attempt + 1

    # The Nth unsuccessful attempt is denied and triggers lockout.
    locked = await reserve_login_attempt(
        db_session,
        email,
        now=start + timedelta(seconds=MAX_LOGIN_ATTEMPTS - 1),
    )
    assert locked.allowed is False
    assert 1 <= locked.retry_after_seconds <= int(LOGIN_LOCKOUT.total_seconds())

    repeated = await reserve_login_attempt(
        db_session,
        email,
        now=start + timedelta(minutes=1),
    )
    assert repeated.allowed is False


@pytest.mark.asyncio
async def test_login_throttle_resets_after_lockout_window(db_session) -> None:
    start = datetime(2026, 12, 12, 10, 0, tzinfo=UTC)
    email = "executive@example.test"

    for attempt in range(MAX_LOGIN_ATTEMPTS):
        await reserve_login_attempt(
            db_session,
            email,
            now=start + timedelta(seconds=attempt),
        )

    after_lockout = await reserve_login_attempt(
        db_session,
        email,
        now=start + LOGIN_LOCKOUT + timedelta(seconds=MAX_LOGIN_ATTEMPTS + 1),
    )
    assert after_lockout.allowed is True


@pytest.mark.asyncio
async def test_login_throttle_persists_only_a_keyed_digest_and_success_clears_it(
    db_session,
) -> None:
    email = "private.executive@example.test"
    await reserve_login_attempt(db_session, email)

    row = await db_session.scalar(select(AuthLoginAttempt))
    assert row is not None
    assert row.identifier_hash != email
    assert len(row.identifier_hash) == 64

    await clear_login_attempts(db_session, email)
    assert await db_session.scalar(select(AuthLoginAttempt)) is None
