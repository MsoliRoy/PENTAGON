from __future__ import annotations

import hashlib
import hmac
import math
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import case, delete
from sqlalchemy.dialects.postgresql import insert as postgresql_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.core.config import settings
from pentagon.identity.models import AuthLoginAttempt

# Lock is applied on the Nth unsuccessful attempt within the window (N=8):
# attempts 1..7 are allowed (and recorded), attempt 8 is denied and starts lockout.
MAX_LOGIN_ATTEMPTS = 8
LOGIN_WINDOW = timedelta(minutes=15)
LOGIN_LOCKOUT = timedelta(minutes=15)
RECORD_TTL = timedelta(days=1)


@dataclass(frozen=True, slots=True)
class LoginAttemptDecision:
    allowed: bool
    retry_after_seconds: int = 0


def _identifier_digest(email: str) -> str:
    """Key the normalized account identifier without storing it in plaintext."""
    pepper = settings.jwt_secret_key.get_secret_value().encode("utf-8")
    message = b"pentagon-login:" + email.strip().lower().encode("utf-8")
    return hmac.new(pepper, message, hashlib.sha256).hexdigest()


async def reserve_login_attempt(
    session: AsyncSession,
    email: str,
    *,
    now: datetime | None = None,
) -> LoginAttemptDecision:
    """Atomically reserve one account login attempt across API instances."""
    current = now or datetime.now(UTC)
    digest = _identifier_digest(email)

    dialect = session.get_bind().dialect.name
    if dialect == "postgresql":
        insert = postgresql_insert
    elif dialect == "sqlite":
        insert = sqlite_insert
    else:
        raise RuntimeError(f"Unsupported login throttle database dialect: {dialect}")

    # Opportunistically remove expired identifiers. The indexed timestamp prevents
    # unbounded accumulation from attempts against arbitrary, non-existent emails.
    await session.execute(
        delete(AuthLoginAttempt).where(
            AuthLoginAttempt.updated_at < current - RECORD_TTL
        )
    )

    window_expired = AuthLoginAttempt.window_started_at <= current - LOGIN_WINDOW
    currently_locked = (
        AuthLoginAttempt.locked_until.is_not(None)
        & (AuthLoginAttempt.locked_until > current)
    )
    next_count = case(
        (currently_locked, AuthLoginAttempt.attempt_count),
        (window_expired, 1),
        else_=AuthLoginAttempt.attempt_count + 1,
    )
    next_lock = case(
        (currently_locked, AuthLoginAttempt.locked_until),
        (window_expired, None),
        (
            AuthLoginAttempt.attempt_count + 1 >= MAX_LOGIN_ATTEMPTS,
            current + LOGIN_LOCKOUT,
        ),
        else_=None,
    )
    next_window = case(
        (currently_locked, AuthLoginAttempt.window_started_at),
        (window_expired, current),
        else_=AuthLoginAttempt.window_started_at,
    )
    next_updated = case(
        (currently_locked, AuthLoginAttempt.updated_at),
        else_=current,
    )

    statement = (
        insert(AuthLoginAttempt)
        .values(
            identifier_hash=digest,
            window_started_at=current,
            attempt_count=1,
            locked_until=None,
            updated_at=current,
        )
        .on_conflict_do_update(
            index_elements=[AuthLoginAttempt.identifier_hash],
            set_={
                "window_started_at": next_window,
                "attempt_count": next_count,
                "locked_until": next_lock,
                "updated_at": next_updated,
            },
        )
        .returning(AuthLoginAttempt.attempt_count, AuthLoginAttempt.locked_until)
    )
    row = (await session.execute(statement)).one()
    locked_until = row.locked_until
    if locked_until is None:
        return LoginAttemptDecision(allowed=True)

    # SQLite may return a naive datetime for a timezone-aware column.
    if locked_until.tzinfo is None:
        locked_until = locked_until.replace(tzinfo=UTC)
    retry_after = max(1, math.ceil((locked_until - current).total_seconds()))
    return LoginAttemptDecision(allowed=False, retry_after_seconds=retry_after)


async def clear_login_attempts(session: AsyncSession, email: str) -> None:
    """Reset failed-attempt state after a successful password authentication."""
    await session.execute(
        delete(AuthLoginAttempt).where(
            AuthLoginAttempt.identifier_hash == _identifier_digest(email)
        )
    )
