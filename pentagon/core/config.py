from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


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

    @model_validator(mode="after")
    def validate_production_secrets(self) -> "Settings":
        if self.environment.lower() == "production":
            secret = self.jwt_secret_key.get_secret_value()
            if len(secret) < 32 or secret.startswith("local-only"):
                raise ValueError("Production requires a unique JWT secret of at least 32 characters.")
        if self.access_token_minutes < 5 or self.access_token_minutes > 120:
            raise ValueError("ACCESS_TOKEN_MINUTES must be between 5 and 120.")
        return self


settings = Settings()
