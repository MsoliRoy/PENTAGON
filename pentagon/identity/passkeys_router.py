import base64
import json
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from webauthn import (
    base64url_to_bytes,
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    AuthenticatorTransport,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from pentagon.core.config import settings
from pentagon.core.database import get_session
from pentagon.core.security import verify_password
from pentagon.identity.auth_throttle import clear_login_attempts, reserve_login_attempt
from pentagon.identity.dependencies import get_current_user
from pentagon.identity.models import (
    AuthSession,
    PasskeyCredential,
    User,
    WebAuthnChallenge,
)
from pentagon.identity.recovery import consume_recovery_code, issue_recovery_codes

router = APIRouter(tags=["passkeys"])
_CHALLENGE_TTL = timedelta(minutes=5)
_STEP_UP_TTL = timedelta(minutes=5)


class ReauthenticationPayload(BaseModel):
    password: str = Field(min_length=1, max_length=1024)


class ChallengePayload(BaseModel):
    challenge_id: UUID
    credential: dict[str, Any]


class RegistrationVerificationPayload(ChallengePayload):
    name: str = Field(default="Passkey", min_length=1, max_length=100)


class RecoveryCodePayload(BaseModel):
    code: str = Field(min_length=1, max_length=64)


class AuthSessionRead(BaseModel):
    id: UUID
    created_at: datetime
    expires_at: datetime
    user_agent: str | None
    is_current: bool


class PasskeyRead(BaseModel):
    id: UUID
    name: str
    created_at: datetime
    last_used_at: datetime | None
    device_type: str
    backed_up: bool
    credential_id: str


def _b64url(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _json_options(options: object) -> dict[str, Any]:
    return json.loads(options_to_json(options))


def _authenticator_transports(values: list[str] | None) -> list[AuthenticatorTransport]:
    transports: list[AuthenticatorTransport] = []
    for value in values or []:
        try:
            transports.append(AuthenticatorTransport(value))
        except ValueError:
            continue
    return transports


async def _set_user_scope(session: AsyncSession, user_id: UUID) -> None:
    if session.get_bind().dialect.name == "postgresql":
        await session.execute(
            text("SELECT set_config('app.user_id', :user_id, true)"),
            {"user_id": str(user_id)},
        )


async def _current_auth_session(
    request: Request,
    user: User,
    session: AsyncSession,
    *,
    lock: bool = False,
) -> AuthSession:
    session_id = getattr(request.state, "auth_session_id", None)
    if session_id is None:
        raise HTTPException(status_code=401, detail="An authenticated session is required.")
    statement = select(AuthSession).where(
        AuthSession.id == session_id,
        AuthSession.user_id == user.id,
        AuthSession.revoked_at.is_(None),
        AuthSession.expires_at > datetime.now(UTC),
    )
    if lock:
        statement = statement.with_for_update()
    auth_session = await session.scalar(statement)
    if auth_session is None:
        raise HTTPException(status_code=401, detail="The authentication session is no longer active.")
    return auth_session


async def _consume_challenge(
    *,
    challenge_id: UUID,
    user: User,
    auth_session: AuthSession,
    ceremony: str,
    session: AsyncSession,
) -> bytes:
    challenge = await session.scalar(
        select(WebAuthnChallenge)
        .where(
            WebAuthnChallenge.id == challenge_id,
            WebAuthnChallenge.user_id == user.id,
            WebAuthnChallenge.auth_session_id == auth_session.id,
            WebAuthnChallenge.ceremony == ceremony,
            WebAuthnChallenge.consumed_at.is_(None),
            WebAuthnChallenge.expires_at > datetime.now(UTC),
        )
        .with_for_update()
    )
    if challenge is None:
        raise HTTPException(status_code=400, detail="WebAuthn challenge is expired, consumed or invalid.")

    challenge.consumed_at = datetime.now(UTC)
    encoded_challenge = challenge.challenge
    await session.commit()
    await _set_user_scope(session, user.id)
    try:
        return base64url_to_bytes(encoded_challenge)
    except Exception:
        raise HTTPException(status_code=400, detail="WebAuthn challenge is invalid.") from None


def _store_challenge(
    *,
    user: User,
    auth_session: AuthSession,
    ceremony: str,
    challenge: bytes,
    session: AsyncSession,
) -> UUID:
    challenge_id = uuid4()
    session.add(
        WebAuthnChallenge(
            id=challenge_id,
            user_id=user.id,
            auth_session_id=auth_session.id,
            challenge=_b64url(challenge),
            ceremony=ceremony,
            expires_at=datetime.now(UTC) + _CHALLENGE_TTL,
        )
    )
    return challenge_id


@router.post("/auth/reauth")
async def reauthenticate(
    payload: ReauthenticationPayload,
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, bool]:
    auth_session = await _current_auth_session(request, user, session, lock=True)
    throttle = await reserve_login_attempt(session, user.email)
    if not throttle.allowed:
        await session.commit()
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many unsuccessful verification attempts. Try again later.",
            headers={"Retry-After": str(throttle.retry_after_seconds)},
        )
    if not verify_password(payload.password, user.password_hash):
        await session.commit()
        raise HTTPException(status_code=401, detail="Password confirmation failed.")
    await clear_login_attempts(session, user.email)
    auth_session.password_verified_at = datetime.now(UTC)
    await session.commit()
    return {"reauthenticated": True}


@router.get("/auth/passkeys", response_model=list[PasskeyRead])
async def list_passkeys(
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[PasskeyRead]:
    records = await session.scalars(
        select(PasskeyCredential)
        .where(
            PasskeyCredential.user_id == user.id,
            PasskeyCredential.revoked_at.is_(None),
        )
        .order_by(PasskeyCredential.created_at.desc())
    )
    return [
        PasskeyRead(
            id=item.id,
            name=item.name,
            created_at=item.created_at,
            last_used_at=item.last_used_at,
            device_type=item.device_type,
            backed_up=item.backed_up,
            credential_id=_b64url(item.credential_id),
        )
        for item in records.all()
    ]


@router.post("/auth/passkeys/registration/options")
async def registration_options(
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    auth_session = await _current_auth_session(request, user, session)
    verified_at = auth_session.password_verified_at
    if verified_at is None or verified_at < datetime.now(UTC) - _STEP_UP_TTL:
        raise HTTPException(status_code=403, detail="Confirm your password before registering a passkey.")

    credentials = list(
        (
            await session.scalars(
                select(PasskeyCredential).where(
                    PasskeyCredential.user_id == user.id,
                    PasskeyCredential.revoked_at.is_(None),
                )
            )
        ).all()
    )
    challenge = secrets.token_bytes(32)
    options = generate_registration_options(
        rp_id=settings.webauthn_rp_id,
        rp_name=settings.webauthn_rp_name,
        user_id=user.id.bytes,
        user_name=user.email,
        user_display_name=user.display_name,
        challenge=challenge,
        exclude_credentials=[
            PublicKeyCredentialDescriptor(id=item.credential_id) for item in credentials
        ],
        authenticator_selection=AuthenticatorSelectionCriteria(
            resident_key=ResidentKeyRequirement.REQUIRED,
            user_verification=UserVerificationRequirement.REQUIRED,
        ),
        timeout=60000,
    )
    challenge_id = _store_challenge(
        user=user,
        auth_session=auth_session,
        ceremony="registration",
        challenge=challenge,
        session=session,
    )
    await session.commit()
    return {"challenge_id": str(challenge_id), "public_key": _json_options(options)}


@router.post("/auth/passkeys/registration/verify", status_code=status.HTTP_201_CREATED)
async def verify_registration(
    payload: RegistrationVerificationPayload,
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    auth_session = await _current_auth_session(request, user, session)
    expected_challenge = await _consume_challenge(
        challenge_id=payload.challenge_id,
        user=user,
        auth_session=auth_session,
        ceremony="registration",
        session=session,
    )
    try:
        verification = verify_registration_response(
            credential=payload.credential,
            expected_challenge=expected_challenge,
            expected_rp_id=settings.webauthn_rp_id,
            expected_origin=settings.webauthn_origin,
            require_user_verification=True,
        )
    except Exception:
        raise HTTPException(status_code=400, detail="Passkey registration verification failed.") from None

    response = payload.credential.get("response")
    transports = response.get("transports", []) if isinstance(response, dict) else []
    if not isinstance(transports, list) or not all(isinstance(item, str) for item in transports):
        transports = []
    device_type = getattr(verification.credential_device_type, "value", verification.credential_device_type)
    record = PasskeyCredential(
        user_id=user.id,
        credential_id=verification.credential_id,
        credential_public_key=verification.credential_public_key,
        sign_count=verification.sign_count,
        transports=transports,
        device_type=str(device_type),
        backed_up=verification.credential_backed_up,
        name=payload.name.strip() or "Passkey",
        created_at=datetime.now(UTC),
    )
    session.add(record)
    try:
        await session.commit()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=409, detail="This passkey is already registered.") from None

    return {
        "id": str(record.id),
        "name": record.name,
        "device_type": record.device_type,
        "backed_up": record.backed_up,
        "created_at": record.created_at.isoformat() if record.created_at else None,
    }


@router.post("/auth/passkeys/authentication/options")
async def authentication_options(
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    auth_session = await _current_auth_session(request, user, session)
    credentials = list(
        (
            await session.scalars(
                select(PasskeyCredential).where(
                    PasskeyCredential.user_id == user.id,
                    PasskeyCredential.revoked_at.is_(None),
                )
            )
        ).all()
    )
    if not credentials:
        raise HTTPException(status_code=409, detail="No active passkey is registered.")

    challenge = secrets.token_bytes(32)
    options = generate_authentication_options(
        rp_id=settings.webauthn_rp_id,
        challenge=challenge,
        allow_credentials=[
            PublicKeyCredentialDescriptor(
                id=item.credential_id,
                transports=_authenticator_transports(item.transports),
            )
            for item in credentials
        ],
        user_verification=UserVerificationRequirement.REQUIRED,
        timeout=60000,
    )
    challenge_id = _store_challenge(
        user=user,
        auth_session=auth_session,
        ceremony="authentication",
        challenge=challenge,
        session=session,
    )
    await session.commit()
    return {"challenge_id": str(challenge_id), "public_key": _json_options(options)}


@router.post("/auth/passkeys/authentication/verify")
async def verify_authentication(
    payload: ChallengePayload,
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    auth_session = await _current_auth_session(request, user, session, lock=True)
    expected_challenge = await _consume_challenge(
        challenge_id=payload.challenge_id,
        user=user,
        auth_session=auth_session,
        ceremony="authentication",
        session=session,
    )
    raw_id = payload.credential.get("rawId")
    if not isinstance(raw_id, str):
        raise HTTPException(status_code=400, detail="Passkey credential identifier is missing.")
    try:
        credential_id = base64url_to_bytes(raw_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Passkey credential identifier is invalid.") from None

    credential = await session.scalar(
        select(PasskeyCredential).where(
            PasskeyCredential.user_id == user.id,
            PasskeyCredential.credential_id == credential_id,
            PasskeyCredential.revoked_at.is_(None),
        )
    )
    if credential is None:
        raise HTTPException(status_code=401, detail="Passkey is not registered to this account.")

    try:
        verification = verify_authentication_response(
            credential=payload.credential,
            expected_challenge=expected_challenge,
            expected_rp_id=settings.webauthn_rp_id,
            expected_origin=settings.webauthn_origin,
            credential_public_key=credential.credential_public_key,
            credential_current_sign_count=credential.sign_count,
            require_user_verification=True,
        )
    except Exception:
        raise HTTPException(status_code=401, detail="Passkey authentication verification failed.") from None

    now = datetime.now(UTC)
    credential.sign_count = verification.new_sign_count
    credential.last_used_at = now
    auth_session.mfa_verified_at = now
    await session.commit()
    return {"verified": True, "verified_at": now.isoformat()}  # type: ignore[return-value]


@router.delete("/auth/passkeys/{credential_id}")
async def revoke_passkey(
    credential_id: str,
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, bool]:
    auth_session = await _current_auth_session(request, user, session, lock=True)
    verified_at = auth_session.mfa_verified_at
    if verified_at is None or verified_at < datetime.now(UTC) - _STEP_UP_TTL:
        raise HTTPException(status_code=403, detail="Verify a passkey before removing a credential.")
    try:
        raw_credential_id = base64url_to_bytes(credential_id)
    except Exception:
        raise HTTPException(status_code=400, detail="Passkey credential identifier is invalid.") from None
    credential = await session.scalar(
        select(PasskeyCredential).where(
            PasskeyCredential.user_id == user.id,
            PasskeyCredential.credential_id == raw_credential_id,
            PasskeyCredential.revoked_at.is_(None),
        )
    )
    if credential is None:
        raise HTTPException(status_code=404, detail="Passkey not found.")
    if settings.require_mfa_for_sensitive_actions:
        active_count = await session.scalar(
            select(func.count(PasskeyCredential.id)).where(
                PasskeyCredential.user_id == user.id,
                PasskeyCredential.revoked_at.is_(None),
            )
        )
        if active_count is not None and active_count <= 1:
            raise HTTPException(
                status_code=409,
                detail="Register a second passkey before removing the only active credential.",
            )
    credential.revoked_at = datetime.now(UTC)
    await session.commit()
    return {"revoked": True}


@router.post("/auth/recovery-codes", status_code=status.HTTP_201_CREATED)
async def generate_recovery_codes(
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    auth_session = await _current_auth_session(request, user, session, lock=True)
    verified_at = auth_session.mfa_verified_at
    if verified_at is None or verified_at < datetime.now(UTC) - _STEP_UP_TTL:
        raise HTTPException(
            status_code=403,
            detail="Verify a registered passkey before generating recovery codes.",
        )
    codes = await issue_recovery_codes(session, user.id)
    await session.commit()
    return {"codes": codes, "generated_at": datetime.now(UTC).isoformat()}


@router.post("/auth/recovery-codes/verify")
async def verify_recovery_code(
    payload: RecoveryCodePayload,
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, Any]:
    auth_session = await _current_auth_session(request, user, session, lock=True)
    throttle = await reserve_login_attempt(session, user.email)
    if not throttle.allowed:
        await session.commit()
        raise HTTPException(
            status_code=429,
            detail="Too many unsuccessful verification attempts. Try again later.",
            headers={"Retry-After": str(throttle.retry_after_seconds)},
        )

    now = datetime.now(UTC)
    consumed = await consume_recovery_code(session, user.id, payload.code, now=now)
    if not consumed:
        await session.commit()
        raise HTTPException(status_code=401, detail="Recovery code is invalid, expired or already used.")

    auth_session.mfa_verified_at = now
    await clear_login_attempts(session, user.email)
    await session.commit()
    return {"verified": True, "verified_at": now.isoformat()}


@router.get("/auth/sessions", response_model=list[AuthSessionRead])
async def list_auth_sessions(
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> list[AuthSessionRead]:
    current = await _current_auth_session(request, user, session)
    now = datetime.now(UTC)
    records = await session.scalars(
        select(AuthSession)
        .where(
            AuthSession.user_id == user.id,
            AuthSession.revoked_at.is_(None),
            AuthSession.expires_at > now,
        )
        .order_by(AuthSession.created_at.desc())
    )
    return [
        AuthSessionRead(
            id=record.id,
            created_at=record.created_at,
            expires_at=record.expires_at,
            user_agent=record.user_agent,
            is_current=record.id == current.id,
        )
        for record in records.all()
    ]


@router.delete("/auth/sessions/{session_id}")
async def revoke_auth_session(
    session_id: UUID,
    request: Request,
    user: User = Depends(get_current_user),
    session: AsyncSession = Depends(get_session),
) -> dict[str, bool]:
    current = await _current_auth_session(request, user, session, lock=True)
    target = await session.scalar(
        select(AuthSession)
        .where(AuthSession.id == session_id, AuthSession.user_id == user.id)
        .with_for_update()
    )
    if target is None or target.revoked_at is not None or target.expires_at <= datetime.now(UTC):
        raise HTTPException(status_code=404, detail="Active session not found.")

    if target.id != current.id:
        verified_at = (
            current.mfa_verified_at
            if settings.require_mfa_for_sensitive_actions
            else current.password_verified_at
        )
        if verified_at is None or verified_at < datetime.now(UTC) - _STEP_UP_TTL:
            raise HTTPException(
                status_code=403,
                detail="Recent step-up verification is required to revoke another device session.",
            )

    target.revoked_at = datetime.now(UTC)
    target.revoke_reason = "device_revoked" if target.id != current.id else "logout"
    await session.commit()
    return {"revoked": True}
