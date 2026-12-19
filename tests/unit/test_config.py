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
        ("cors_allowed_origins", "http://localhost:3000"),
        ("webauthn_origin", "http://pentagon.example.com"),
        ("webauthn_origin", "https://unrelated.example.net"),
        ("require_mfa_for_sensitive_actions", False),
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


def test_blank_github_app_environment_values_are_unconfigured() -> None:
    settings = Settings(
        _env_file=None,
        pentagon_github_app_id="",
        pentagon_github_installation_id="",
        pentagon_github_app_private_key="",
        pentagon_github_allowed_repositories="",
        pentagon_github_workspace_id="",
    )
    assert settings.pentagon_github_configured is False
    assert settings.pentagon_github_repository_list == ()
    assert settings.pentagon_github_workspace_id is None


def test_github_allowlist_rejects_wildcards_and_malformed_values() -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, pentagon_github_allowed_repositories="*")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, pentagon_github_allowed_repositories="PENTAGON")


def test_production_rejects_partial_github_app_configuration() -> None:
    with pytest.raises(ValidationError):
        _production_settings(pentagon_github_app_id="12345")


def test_blank_oxcart_environment_values_are_unconfigured() -> None:
    settings = Settings(
        _env_file=None,
        pentagon_oxcart_base_url="",
        pentagon_oxcart_client_id="",
        pentagon_oxcart_client_secret="",
        pentagon_oxcart_workspace_id="",
    )
    assert settings.pentagon_oxcart_configured is False
    assert settings.pentagon_oxcart_workspace_id is None


def test_oxcart_connection_requires_all_four_server_side_values() -> None:
    with pytest.raises(ValidationError):
        Settings(
            _env_file=None,
            pentagon_oxcart_base_url="https://oxcart.example.com",
            pentagon_oxcart_client_id="oxc_" + "c" * 24,
        )


def test_production_oxcart_connection_requires_https_and_workspace_binding() -> None:
    common = {
        "pentagon_oxcart_client_id": "oxc_" + "c" * 24,
        "pentagon_oxcart_client_secret": SecretStr("oxcart_cs_" + "s" * 64),
        "pentagon_oxcart_workspace_id": "8d139db0-8256-4f52-9f16-0e8f3fb9bb17",
    }
    settings = _production_settings(
        pentagon_oxcart_base_url="https://oxcart.example.com",
        **common,
    )
    assert settings.pentagon_oxcart_configured is True

    with pytest.raises(ValidationError):
        _production_settings(
            pentagon_oxcart_base_url="http://oxcart.example.com",
            **common,
        )


@pytest.mark.parametrize(
    "url",
    [
        "https://user:password@oxcart.example.com",
        "https://oxcart.example.com/api/v1",
        "https://oxcart.example.com/?token=unsafe",
        "file:///etc/passwd",
    ],
)
def test_oxcart_base_url_rejects_credentials_paths_and_non_http_schemes(url: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, pentagon_oxcart_base_url=url)


def test_github_app_configuration_requires_one_explicit_workspace() -> None:
    credentials = {
        "pentagon_github_app_id": "12345",
        "pentagon_github_installation_id": "67890",
        "pentagon_github_app_private_key": "test-private-key",
        "pentagon_github_allowed_repositories": "MsoliRoy/PENTAGON",
    }
    with pytest.raises(ValidationError):
        Settings(_env_file=None, **credentials)

    settings = Settings(
        _env_file=None,
        **credentials,
        pentagon_github_workspace_id="8d139db0-8256-4f52-9f16-0e8f3fb9bb17",
    )
    assert settings.pentagon_github_configured is True
