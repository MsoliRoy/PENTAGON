import pytest
from pydantic import SecretStr, ValidationError

from pentagon.core.config import Settings, validate_migration_database_credentials


def _production_settings(**overrides: object) -> Settings:
    values: dict[str, object] = {
        "environment": "production",
        "database_url": (
            "postgresql+asyncpg://pentagon_app:"
            "runtime-db-credential-9f4b2d7a1c6e8f3a5b0d2c7e1a4f6b8d@db.internal:5432/pentagon"
        ),
        "migration_database_url": (
            "postgresql+asyncpg://pentagon_migrator:"
            "migration-db-credential-7c2a9e4b1d6f8a3c5e0b2d7f1a4c6e9b@db.internal:5432/pentagon"
        ),
        "jwt_secret_key": SecretStr(
            "unique-production-jwt-signing-secret-9f4b2d7a1c6e8f3a5b0d"
        ),
        "access_token_minutes": 20,
        "webauthn_rp_id": "pentagon.example.com",
        "webauthn_rp_name": "PENTAGON",
        "webauthn_origin": "https://pentagon.example.com",
        "require_mfa_for_sensitive_actions": True,
    }
    values.update(overrides)
    return Settings(_env_file=None, **values)


def test_production_configuration_accepts_separate_strong_credentials() -> None:
    settings = _production_settings()
    assert settings.environment == "production"


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("jwt_secret_key", SecretStr("local-only-change-this-secret-before-use-000000000000")),
        (
            "database_url",
            "postgresql+asyncpg://pentagon_app:local-app-password-change-me@db:5432/pentagon",
        ),
        (
            "database_url",
            "postgresql+asyncpg://postgres:strong-password-1234567890123456789012345678@db:5432/pentagon",
        ),
        (
            "database_url",
            "postgresql+asyncpg://pentagon_app:strong-password-1234567890123456789012345678@localhost:5432/pentagon",
        ),
        ("access_token_minutes", 60),
        ("webauthn_origin", "http://pentagon.example.com"),
        ("webauthn_origin", "https://unrelated.example.net"),
        ("require_mfa_for_sensitive_actions", False),
        ("cors_allowed_origins", "http://localhost:3000"),
    ],
)
def test_production_configuration_rejects_unsafe_values(field: str, value: object) -> None:
    with pytest.raises(ValidationError):
        _production_settings(**{field: value})


def test_production_requires_distinct_migration_role_and_password() -> None:
    runtime_url = (
        "postgresql+asyncpg://pentagon_app:"
        "runtime-db-credential-9f4b2d7a1c6e8f3a5b0d2c7e1a4f6b8d@db.internal:5432/pentagon"
    )
    with pytest.raises(ValueError):
        validate_migration_database_credentials(
            "postgresql+asyncpg://pentagon_migrator:"
            "runtime-db-credential-9f4b2d7a1c6e8f3a5b0d2c7e1a4f6b8d@db.internal:5432/pentagon",
            runtime_url,
            "production",
        )


def test_development_keeps_local_defaults() -> None:
    settings = Settings(_env_file=None, environment="development")
    assert settings.environment == "development"
