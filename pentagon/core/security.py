import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerifyMismatchError

from pentagon.core.config import settings

_password_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    if len(password) < 12:
        raise ValueError("Passwords must contain at least 12 characters.")
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError):
        return False


def create_refresh_token(session_id: UUID) -> str:
    return f"ptr_{session_id.hex}.{secrets.token_urlsafe(48)}"


def parse_refresh_token(token: str) -> UUID | None:
    if not token.startswith("ptr_") or "." not in token:
        return None
    session_part, secret_part = token[4:].split(".", 1)
    if len(secret_part) < 40 or not all(
        character.isalnum() or character in "_-" for character in secret_part
    ):
        return None
    try:
        return UUID(hex=session_part)
    except ValueError:
        return None


def hash_refresh_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def create_access_token(
    subject: UUID,
    session_id: UUID | None = None,
) -> tuple[str, int]:
    expires_in = settings.access_token_minutes * 60
    now = datetime.now(UTC)
    payload = {
        "sub": str(subject),
        "sid": str(session_id or uuid4()),
        "iss": settings.jwt_issuer,
        "aud": settings.jwt_audience,
        "iat": now,
        "exp": now + timedelta(seconds=expires_in),
        "jti": str(uuid4()),
    }
    token = jwt.encode(
        payload,
        settings.jwt_secret_key.get_secret_value(),
        algorithm="HS256",
    )
    return token, expires_in


def decode_access_token_claims(token: str) -> tuple[UUID, UUID]:
    payload = jwt.decode(
        token,
        settings.jwt_secret_key.get_secret_value(),
        algorithms=["HS256"],
        issuer=settings.jwt_issuer,
        audience=settings.jwt_audience,
        options={"require": ["sub", "sid", "iss", "aud", "iat", "exp", "jti"]},
    )
    return UUID(payload["sub"]), UUID(payload["sid"])


def decode_access_token(token: str) -> UUID:
    user_id, _session_id = decode_access_token_claims(token)
    return user_id
