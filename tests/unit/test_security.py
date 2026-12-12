from uuid import uuid4

import jwt
import pytest

from pentagon.core.security import (
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)


def test_password_hash_verifies_without_storing_plaintext() -> None:
    password = "a-long-test-password-2026"
    password_hash = hash_password(password)
    assert password_hash != password
    assert verify_password(password, password_hash)
    assert not verify_password("incorrect-password", password_hash)


def test_short_password_is_rejected() -> None:
    with pytest.raises(ValueError):
        hash_password("short")


def test_access_token_round_trip() -> None:
    user_id = uuid4()
    token, expires_in = create_access_token(user_id)
    assert expires_in >= 300
    assert decode_access_token(token) == user_id


def test_tampered_access_token_is_rejected() -> None:
    token, _ = create_access_token(uuid4())
    with pytest.raises(jwt.InvalidTokenError):
        decode_access_token(token + "tampered")
