import urllib.parse

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PLACEHOLDER_MARKERS = (
    "change-me",
    "replace-with",
    "local-only",
    "password",
    "example",
)


def _database_parts(database_url: str) -> tuple[str, str, str]:
    try:
        parsed = urllib.parse.urlsplit(database_url)
        username = urllib.parse.unquote(parsed.username or "")
        password = urllib.parse.unquote(parsed.password or "")
        hostname = parsed.hostname or ""
    except ValueError:
        return "", "", ""
    return username, password, hostname


def _is_production_secret(value: str) -> bool:
    lowered = value.lower()
    return len(value) >= 32 and not any(
        marker in lowered for marker in _PLACEHOLDER_MARKERS
    )


def validate_migration_database_credentials(
    migration_database_url: str | None,
    runtime_database_url: str,
    environment: str,
) -> None:
    if environment.lower() != "production":
        return
    if not migration_database_url:
        raise ValueError("Production migrations require MIGRATION_DATABASE_URL.")

    migration_user, migration_password, migration_host = _database_parts(
        migration_database_url
    )
    runtime_user, runtime_password, _ = _database_parts(runtime_database_url)
    if not migration_database_url.startswith(("postgresql://", "postgresql+asyncpg://")):
        raise ValueError("Production MIGRATION_DATABASE_URL must use PostgreSQL.")
    if migration_user != "pentagon_migrator":
        raise ValueError("Production migrations must use the pentagon_migrator database role.")
    if not _is_production_secret(migration_password):
        raise ValueError("Production migration database password must be unique and non-placeholder.")
    if not migration_host or migration_host in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("Production migration database must use a non-loopback host.")
    if migration_password == runtime_password or runtime_user != "pentagon_app":
        raise ValueError("Migration and runtime database credentials must be distinct least-privilege roles.")


def _parse_csv(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "PENTAGON API"
    environment: str = "development"
    api_prefix: str = "/api/v1"
    database_url: str = (
        "postgresql+asyncpg://pentagon_app:local-app-password-change-me@localhost:5433/pentagon"
    )
    migration_database_url: str | None = None
    jwt_secret_key: SecretStr = SecretStr(
        "local-only-change-this-secret-before-use-000000000000"
    )
    jwt_issuer: str = "pentagon"
    jwt_audience: str = "pentagon-api"
    access_token_minutes: int = 30
    refresh_token_days: int = 30
    webauthn_rp_id: str = "localhost"
    webauthn_rp_name: str = "PENTAGON"
    webauthn_origin: str = "http://localhost:3000"
    require_mfa_for_sensitive_actions: bool = False
    cors_allowed_origins: str = ""
    trusted_proxy_cidrs: str = ""
    max_output_tokens: int = Field(default=1024, ge=128, le=4096)
    default_monthly_token_budget: int = Field(default=1000000, ge=10000, le=1000000000)

    @property
    def cors_origin_list(self) -> list[str]:
        return _parse_csv(self.cors_allowed_origins)

    @property
    def trusted_proxy_cidr_list(self) -> list[str]:
        return _parse_csv(self.trusted_proxy_cidrs)

    @model_validator(mode="after")
    def validate_runtime_configuration(self) -> "Settings":
        environment = self.environment.lower().strip()
        if environment == "production":
            secret = self.jwt_secret_key.get_secret_value()
            if not _is_production_secret(secret):
                raise ValueError(
                    "Production requires a unique JWT secret of at least 32 characters."
                )

            username, password, hostname = _database_parts(self.database_url)
            if not self.database_url.startswith(("postgresql://", "postgresql+asyncpg://")):
                raise ValueError("Production DATABASE_URL must use PostgreSQL.")
            if username != "pentagon_app":
                raise ValueError("The API must connect with the pentagon_app runtime role.")
            if not _is_production_secret(password):
                raise ValueError(
                    "Production runtime database password must be unique and non-placeholder."
                )
            if not hostname or hostname in {"localhost", "127.0.0.1", "::1"}:
                raise ValueError("Production DATABASE_URL must use a non-loopback host.")
            validate_migration_database_credentials(
                self.migration_database_url,
                self.database_url,
                self.environment,
            )
            origin = urllib.parse.urlsplit(self.webauthn_origin)
            origin_host = (origin.hostname or "").lower()
            rp_id = self.webauthn_rp_id.lower().strip(".")
            if (
                origin.scheme != "https"
                or not origin_host
                or not rp_id
                or not (origin_host == rp_id or origin_host.endswith("." + rp_id))
            ):
                raise ValueError(
                    "Production WebAuthn requires an HTTPS origin bound to the configured RP ID."
                )
            if not self.require_mfa_for_sensitive_actions:
                raise ValueError(
                    "Production must require recent MFA for sensitive governance actions."
                )
            cors_origins = self.cors_origin_list
            if cors_origins:
                for allowed in cors_origins:
                    parsed = urllib.parse.urlsplit(allowed)
                    if parsed.scheme != "https" or not parsed.hostname:
                        raise ValueError(
                            "Production CORS_ALLOWED_ORIGINS must contain explicit https:// origins."
                        )

        if self.access_token_minutes < 5 or self.access_token_minutes > 120:
            raise ValueError("ACCESS_TOKEN_MINUTES must be between 5 and 120.")
        if environment == "production" and self.access_token_minutes > 30:
            raise ValueError("Production access tokens must expire within 30 minutes.")
        if self.refresh_token_days < 1 or self.refresh_token_days > 90:
            raise ValueError("REFRESH_TOKEN_DAYS must be between 1 and 90.")
        return self


settings = Settings()
