from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import select
from starlette.requests import Request

from pentagon.identity.models import AuthSession, MFARecoveryCode, User
from pentagon.identity.passkeys_router import list_auth_sessions, revoke_auth_session
from pentagon.identity.recovery import (
    RECOVERY_CODE_COUNT,
    consume_recovery_code,
    issue_recovery_codes,
)


def make_request(session_id) -> Request:
    request = Request(
        {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/api/v1/auth/sessions",
            "raw_path": b"/api/v1/auth/sessions",
            "query_string": b"",
            "headers": [],
            "client": ("127.0.0.1", 12345),
            "server": ("testserver", 80),
        }
    )
    request.state.auth_session_id = session_id
    return request


async def make_user(db_session) -> User:
    user = User(
        id=uuid4(),
        email=f"{uuid4().hex}@example.test",
        display_name="Security Test",
        password_hash="unused-test-hash",
        is_active=True,
    )
    db_session.add(user)
    await db_session.commit()
    return user


@pytest.mark.asyncio
async def test_recovery_codes_are_one_time_rotatable_and_digest_only(db_session) -> None:
    user = await make_user(db_session)
    now = datetime.now(UTC)

    codes = await issue_recovery_codes(db_session, user.id, now=now)
    assert len(codes) == RECOVERY_CODE_COUNT
    await db_session.commit()

    records = list(
        (
            await db_session.scalars(
                select(MFARecoveryCode).where(
                    MFARecoveryCode.user_id == user.id,
                    MFARecoveryCode.revoked_at.is_(None),
                )
            )
        ).all()
    )
    assert len(records) == RECOVERY_CODE_COUNT
    assert all(record.code_hash not in codes for record in records)

    first = codes[0]
    assert await consume_recovery_code(db_session, user.id, first, now=now) is True
    await db_session.commit()
    assert await consume_recovery_code(db_session, user.id, first, now=now) is False

    replacement = await issue_recovery_codes(
        db_session,
        user.id,
        now=now + timedelta(minutes=1),
    )
    await db_session.commit()
    assert await consume_recovery_code(db_session, user.id, codes[1], now=now) is False
    assert await consume_recovery_code(
        db_session,
        user.id,
        replacement[0],
        now=now + timedelta(minutes=1),
    ) is True


@pytest.mark.asyncio
async def test_session_list_marks_current_and_only_active_sessions(db_session) -> None:
    user = await make_user(db_session)
    now = datetime.now(UTC)
    current = AuthSession(
        id=uuid4(),
        user_id=user.id,
        created_at=now,
        expires_at=now + timedelta(days=5),
        password_verified_at=now,
        user_agent="PENTAGON test browser",
    )
    other = AuthSession(
        id=uuid4(),
        user_id=user.id,
        created_at=now - timedelta(minutes=1),
        expires_at=now + timedelta(days=5),
        user_agent="Other device",
    )
    expired = AuthSession(
        id=uuid4(),
        user_id=user.id,
        created_at=now - timedelta(days=3),
        expires_at=now - timedelta(days=1),
        user_agent="Expired device",
    )
    db_session.add_all([current, other, expired])
    await db_session.commit()

    result = await list_auth_sessions(make_request(current.id), user, db_session)
    assert len(result) == 2
    assert any(item.id == current.id and item.is_current for item in result)
    assert any(item.id == other.id and not item.is_current for item in result)
    assert all(item.id != expired.id for item in result)


@pytest.mark.asyncio
async def test_revoking_another_session_requires_recent_step_up(db_session) -> None:
    user = await make_user(db_session)
    now = datetime.now(UTC)
    current = AuthSession(
        id=uuid4(),
        user_id=user.id,
        created_at=now,
        expires_at=now + timedelta(days=5),
        password_verified_at=now,
    )
    other = AuthSession(
        id=uuid4(),
        user_id=user.id,
        created_at=now,
        expires_at=now + timedelta(days=5),
    )
    db_session.add_all([current, other])
    await db_session.commit()

    await revoke_auth_session(other.id, make_request(current.id), user, db_session)
    await db_session.refresh(other)
    assert other.revoked_at is not None
    assert other.revoke_reason == "device_revoked"


@pytest.mark.asyncio
async def test_revoking_another_session_fails_without_recent_step_up(db_session) -> None:
    user = await make_user(db_session)
    now = datetime.now(UTC)
    current = AuthSession(
        id=uuid4(),
        user_id=user.id,
        created_at=now,
        expires_at=now + timedelta(days=5),
        password_verified_at=now - timedelta(hours=1),
    )
    other = AuthSession(
        id=uuid4(),
        user_id=user.id,
        created_at=now,
        expires_at=now + timedelta(days=5),
    )
    db_session.add_all([current, other])
    await db_session.commit()

    with pytest.raises(HTTPException) as error:
        await revoke_auth_session(other.id, make_request(current.id), user, db_session)
    assert error.value.status_code == 403


@pytest.mark.asyncio
async def test_reauth_password_check_is_throttled(db_session) -> None:
    from fastapi import HTTPException

    from pentagon.core.security import hash_password
    from pentagon.identity.auth_throttle import MAX_LOGIN_ATTEMPTS
    from pentagon.identity.passkeys_router import (
        ReauthenticationPayload,
        reauthenticate,
    )

    user = User(
        id=uuid4(),
        email=f"{uuid4().hex}@example.test",
        display_name="Reauth Test",
        password_hash=hash_password("correct-password-123"),
        is_active=True,
    )
    db_session.add(user)
    await db_session.flush()

    now = datetime.now(UTC)
    auth_session = AuthSession(
        id=uuid4(),
        user_id=user.id,
        created_at=now,
        expires_at=now + timedelta(days=1),
        password_verified_at=now,
        user_agent="test",
    )
    db_session.add(auth_session)
    await db_session.commit()

    payload = ReauthenticationPayload(password="wrong-password")
    request = make_request(auth_session.id)

    for _ in range(MAX_LOGIN_ATTEMPTS - 1):
        with pytest.raises(HTTPException) as exc:
            await reauthenticate(payload, request, user, db_session)
        assert exc.value.status_code == 401

    with pytest.raises(HTTPException) as exc:
        await reauthenticate(payload, request, user, db_session)
    assert exc.value.status_code == 429
    assert exc.value.headers.get("Retry-After") is not None
