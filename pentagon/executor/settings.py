from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ExecutorSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PENTAGON_", extra="ignore")

    worker_token: SecretStr
    api_base_url: str = "http://api:8000/api/v1"
    model_base_url: str = "http://host.docker.internal:11434"
    model_name: str = "qwen2.5:0.5b"
    worker_instance_id: str = "pentagon-advisory-worker-01"
    poll_interval_seconds: int = Field(default=3, ge=1, le=60)
    heartbeat_interval_seconds: int = Field(default=20, ge=5, le=30)
    request_timeout_seconds: int = Field(default=120, ge=10, le=600)
    max_output_tokens: int = Field(default=1024, ge=128, le=4096)

    @field_validator("worker_token")
    @classmethod
    def validate_worker_token(cls, value: SecretStr) -> SecretStr:
        token = value.get_secret_value()
        if not token.startswith("ptw_") or len(token) < 40:
            raise ValueError("A valid workspace-scoped worker credential is required.")
        return value

    @field_validator("api_base_url", "model_base_url")
    @classmethod
    def validate_http_endpoint(cls, value: str) -> str:
        endpoint = value.strip().rstrip("/")
        if not endpoint.startswith(("http://", "https://")):
            raise ValueError("Worker endpoints must use HTTP or HTTPS.")
        return endpoint

    @field_validator("worker_instance_id")
    @classmethod
    def validate_instance_id(cls, value: str) -> str:
        value = value.strip()
        if not 3 <= len(value) <= 120:
            raise ValueError("Worker instance ID must contain 3–120 characters.")
        return value
