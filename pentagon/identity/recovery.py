import hashlib
import hmac
import re
import secrets
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.core.config import settings
from pentagon.identity.models import MFARecoveryCode

RECOVERY_CODE_COUNT = 10
_RECOVERY_CODE_BYTES = 16
_RECOVERY_CODE_PATTERN = re.compile(r"^[0-9A-F]{32}$")


def _normalise_code(value: str) -> str | None:
    compact = "".join(value.upper().split()).replace("-", "")
    if not _RECOVERY_CODE_PATTERN.fullmatch(compact):
        return None
    return compact


def _code_digest(normalised: str) -> str:
    pepper = settings.jwt_secret_key.get_secret_value().encode("utf-8")
    message = b"pentagon-mfa-recovery:" + normalised.encode("ascii")
    return hmac.new(pepper, message, hashlib.sha256).hexdigest()


def _format_code(value: str) -> str:
    return "-".join(value[index : index + 4] for index in range(0, len(value), 4))


async def issue_recovery_codes(
    session: AsyncSession,
    user_id: UUID,
    *,
    now: datetime | None = None,
) -> list[str]:
    """Rotate backup codes, returning plaintext values once to the authenticated caller."""
    current = now or datetime.now(UTC)
    existing = await session.scalars(
        select(MFARecoveryCode)
        .where(
            MFARecoveryCode.user_id == user_id,
            MFARecoveryCode.revoked_at.is_(None),
        )
        .with_for_update()
    )
    for record in existing.all():
        record.revoked_at = current

    values: list[str] = []
    for _ in range(RECOVERY_CODE_COUNT):
        raw = secrets.token_hex(_RECOVERY_CODE_BYTES).upper()
        values.append(_format_code(raw))
        session.add(
            MFARecoveryCode(
                user_id=user_id,
                code_hash=_code_digest(raw),
                created_at=current,
            )
        )
    return values


async def consume_recovery_code(
    session: AsyncSession,
    user_id: UUID,
    value: str,
    *,
    now: datetime | None = None,
) -> bool:
    """Consume one backup code exactly once; plaintext and reusable hashes are never returned."""
    normalised = _normalise_code(value)
    if normalised is None:
        return False
    record = await session.scalar(
        select(MFARecoveryCode)
        .where(
            MFARecoveryCode.user_id == user_id,
            MFARecoveryCode.code_hash == _code_digest(normalised),
            MFARecoveryCode.used_at.is_(None),
            MFARecoveryCode.revoked_at.is_(None),
        )
        .with_for_update()
    )
    if record is None:
        return False
    record.used_at = now or datetime.now(UTC)
    return True
