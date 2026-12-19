import re
import urllib.parse
from uuid import UUID

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_PLACEHOLDER_MARKERS = (
    "change-me",
    "replace-with",
    "local-only",
    "password",
    "example",
)
_GITHUB_REPOSITORY_PATTERN = re.compile(
    r"^[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9][A-Za-z0-9_.-]*$"
)
_OXCART_CLIENT_ID_PATTERN = re.compile(r"^oxc_[A-Za-z0-9_-]{24}$")
_OXCART_CLIENT_SECRET_PATTERN = re.compile(r"^oxcart_cs_[A-Za-z0-9_-]{64}$")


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
    # Server-side GitHub App identity. Never expose these values to the web tier.
    pentagon_github_app_id: str | None = None
    pentagon_github_installation_id: str | None = None
    pentagon_github_app_private_key: SecretStr | None = None
    pentagon_github_allowed_repositories: str = ""
    pentagon_github_workspace_id: UUID | None = None
    pentagon_github_timeout_seconds: int = Field(default=10, ge=2, le=30)
    # One explicit PENTAGON workspace is mapped to one OXCART tenant/client.
    pentagon_oxcart_base_url: str | None = None
    pentagon_oxcart_client_id: str | None = None
    pentagon_oxcart_client_secret: SecretStr | None = None
    pentagon_oxcart_workspace_id: UUID | None = None
    pentagon_oxcart_expected_tenant_id: UUID | None = None
    pentagon_oxcart_expected_organisation_id: UUID | None = None
    pentagon_oxcart_timeout_seconds: int = Field(default=10, ge=2, le=30)
    max_output_tokens: int = Field(default=1024, ge=128, le=4096)
    default_monthly_token_budget: int = Field(default=1000000, ge=10000, le=1000000000)

    @property
    def cors_origin_list(self) -> list[str]:
        return _parse_csv(self.cors_allowed_origins)

    @property
    def trusted_proxy_cidr_list(self) -> list[str]:
        return _parse_csv(self.trusted_proxy_cidrs)

    @field_validator("pentagon_oxcart_base_url", "pentagon_oxcart_client_id", mode="before")
    @classmethod
    def empty_oxcart_values_are_unset(cls, value: str | None) -> str | None:
        return None if value == "" else value

    @field_validator("pentagon_oxcart_client_secret", mode="before")
    @classmethod
    def empty_oxcart_secret_is_unset(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("pentagon_oxcart_workspace_id", mode="before")
    @classmethod
    def empty_oxcart_workspace_is_unset(cls, value: object) -> object:
        return None if value == "" else value

    @field_validator("pentagon_oxcart_expected_tenant_id", "pentagon_oxcart_expected_organisation_id", mode="before")
    @classmethod
    def empty_oxcart_expected_ids_are_unset(cls, value: object) -> object:
        return None if value == "" else value

    @field_validator("pentagon_oxcart_client_id")
    @classmethod
    def validate_oxcart_client_id(cls, value: str | None) -> str | None:
        if value is not None and not _OXCART_CLIENT_ID_PATTERN.fullmatch(value):
            raise ValueError("PENTAGON_OXCART_CLIENT_ID has an invalid service-client format.")
        return value

    @field_validator("pentagon_oxcart_client_secret")
    @classmethod
    def validate_oxcart_client_secret(cls, value: SecretStr | None) -> SecretStr | None:
        if value is not None and not _OXCART_CLIENT_SECRET_PATTERN.fullmatch(
            value.get_secret_value()
        ):
            raise ValueError("PENTAGON_OXCART_CLIENT_SECRET has an invalid service-secret format.")
        return value

    @field_validator("pentagon_oxcart_base_url")
    @classmethod
    def validate_oxcart_base_url(cls, value: str | None) -> str | None:
        if value is None:
            return None
        try:
            parsed = urllib.parse.urlsplit(value)
            port = parsed.port
        except ValueError:
            raise ValueError("PENTAGON_OXCART_BASE_URL must be a valid HTTP(S) origin.") from None
        if (
            parsed.scheme not in {"http", "https"}
            or not parsed.hostname
            or parsed.username
            or parsed.password
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError(
                "PENTAGON_OXCART_BASE_URL must be an HTTP(S) origin without credentials, path, query or fragment."
            )
        if port is not None and not 1 <= port <= 65535:
            raise ValueError("PENTAGON_OXCART_BASE_URL contains an invalid port.")
        return value.rstrip("/")

    @property
    def pentagon_oxcart_configured(self) -> bool:
        return bool(
            self.pentagon_oxcart_base_url
            and self.pentagon_oxcart_client_id
            and self.pentagon_oxcart_client_secret
            and self.pentagon_oxcart_client_secret.get_secret_value().strip()
            and self.pentagon_oxcart_workspace_id
        )

    @field_validator("pentagon_github_allowed_repositories")
    @classmethod
    def validate_github_repository_allowlist(cls, value: str) -> str:
        repositories = [item.strip() for item in value.split(",") if item.strip()]
        if any(not _GITHUB_REPOSITORY_PATTERN.fullmatch(item) for item in repositories):
            raise ValueError(
                "PENTAGON_GITHUB_ALLOWED_REPOSITORIES must contain owner/repository pairs."
            )
        if len({item.casefold() for item in repositories}) != len(repositories):
            raise ValueError("PENTAGON_GITHUB_ALLOWED_REPOSITORIES contains duplicates.")
        return ",".join(repositories)

    @field_validator("pentagon_github_app_id", "pentagon_github_installation_id", mode="before")
    @classmethod
    def empty_github_identifiers_are_unset(cls, value: str | None) -> str | None:
        return None if value == "" else value

    @field_validator("pentagon_github_workspace_id", mode="before")
    @classmethod
    def empty_github_workspace_is_unset(cls, value: object) -> object:
        return None if value == "" else value

    @field_validator("pentagon_github_app_private_key", mode="before")
    @classmethod
    def empty_github_private_key_is_unset(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("pentagon_github_app_id", "pentagon_github_installation_id")
    @classmethod
    def validate_github_numeric_identifiers(cls, value: str | None) -> str | None:
        if value is not None and (not value.isdigit() or len(value) > 24):
            raise ValueError("GitHub App and installation identifiers must be numeric.")
        return value

    @property
    def pentagon_github_repository_list(self) -> tuple[str, ...]:
        return tuple(item for item in self.pentagon_github_allowed_repositories.split(",") if item)

    @property
    def pentagon_github_configured(self) -> bool:
        return bool(
            self.pentagon_github_app_id
            and self.pentagon_github_installation_id
            and self.pentagon_github_app_private_key
            and self.pentagon_github_app_private_key.get_secret_value().strip()
            and self.pentagon_github_repository_list
            and self.pentagon_github_workspace_id
        )

    @model_validator(mode="after")
    def validate_runtime_configuration(self) -> "Settings":
        environment = self.environment.lower().strip()
        oxcart_values_present = any(
            (
                self.pentagon_oxcart_base_url,
                self.pentagon_oxcart_client_id,
                self.pentagon_oxcart_client_secret is not None
                and bool(self.pentagon_oxcart_client_secret.get_secret_value().strip()),
                self.pentagon_oxcart_workspace_id,
            )
        )
        if oxcart_values_present and not self.pentagon_oxcart_configured:
            raise ValueError(
                "OXCART integration requires a base URL, client ID, client secret and one explicit PENTAGON workspace ID."
            )
        github_values_present = any(
            (
                self.pentagon_github_app_id,
                self.pentagon_github_installation_id,
                self.pentagon_github_app_private_key is not None
                and bool(self.pentagon_github_app_private_key.get_secret_value().strip()),
                self.pentagon_github_allowed_repositories,
                self.pentagon_github_workspace_id,
            )
        )
        if github_values_present and not self.pentagon_github_configured:
            raise ValueError(
                "GitHub App configuration requires an App ID, installation ID, private key, explicit repository allowlist and one PENTAGON workspace UUID."
            )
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
            if (
                self.pentagon_oxcart_configured
                and urllib.parse.urlsplit(self.pentagon_oxcart_base_url or "").scheme != "https"
            ):
                raise ValueError("Production OXCART integration requires HTTPS.")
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
