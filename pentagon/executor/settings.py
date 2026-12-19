from ipaddress import ip_address
from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class ExecutorSettings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="PENTAGON_", extra="ignore")

    worker_token: SecretStr
    api_base_url: str = "http://api:8000/api/v1"
    model_provider: Literal["ollama", "roy_ai_gateway"] = "ollama"
    model_base_url: str = "http://host.docker.internal:11434"
    model_name: str = "qwen2.5:0.5b"
    gateway_base_url: str = "http://roy-ai-gateway:8080"
    gateway_api_key: SecretStr | None = None
    gateway_model_name: str = "local/qwen2.5:0.5b"
    gateway_max_output_tokens: int = Field(default=256, ge=32, le=256)
    worker_instance_id: str = "pentagon-advisory-worker-01"
    poll_interval_seconds: int = Field(default=3, ge=1, le=60)
    heartbeat_interval_seconds: int = Field(default=20, ge=5, le=30)
    request_timeout_seconds: int = Field(default=120, ge=10, le=600)
    max_output_tokens: int = Field(default=1024, ge=128, le=4096)
    sandbox_memory_mb: int = Field(default=512, ge=256, le=768)
    sandbox_cpu_seconds: int = Field(default=180, ge=30, le=600)
    sandbox_max_processes: int = Field(default=8, ge=2, le=16)
    sandbox_max_open_files: int = Field(default=32, ge=16, le=128)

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
        try:
            parsed = urlsplit(endpoint)
        except ValueError:
            raise ValueError("Worker endpoints must use a valid HTTP or HTTPS URL.") from None
        if parsed.scheme not in {"http", "https"} or not parsed.hostname:
            raise ValueError("Worker endpoints must use a valid HTTP or HTTPS URL.")
        if parsed.username or parsed.password or parsed.fragment:
            raise ValueError("Worker endpoint URLs cannot contain credentials or fragments.")
        return endpoint

    @field_validator("gateway_base_url")
    @classmethod
    def validate_gateway_base_url(cls, value: str) -> str:
        endpoint = value.strip().rstrip("/")
        try:
            parsed = urlsplit(endpoint)
            hostname = parsed.hostname
            _ = parsed.port
        except ValueError:
            raise ValueError("Gateway endpoint must be a valid HTTP or HTTPS URL.") from None
        if (
            parsed.scheme not in {"http", "https"}
            or not hostname
            or parsed.username
            or parsed.password
            or parsed.path not in {"", "/"}
            or parsed.query
            or parsed.fragment
        ):
            raise ValueError("Gateway endpoint must contain only a scheme, host and optional port.")
        if parsed.scheme == "http":
            local_host = hostname == "localhost" or "." not in hostname
            try:
                local_host = local_host or ip_address(hostname).is_loopback
            except ValueError:
                pass
            if not local_host:
                raise ValueError("Non-local gateway endpoints must use HTTPS.")
        return endpoint

    @field_validator("gateway_api_key")
    @classmethod
    def validate_gateway_api_key(cls, value: SecretStr | None) -> SecretStr | None:
        if value is None or not value.get_secret_value():
            return None
        if len(value.get_secret_value()) < 32:
            raise ValueError("Gateway application credential must contain at least 32 characters.")
        return value

    @model_validator(mode="after")
    def validate_gateway_mode(self) -> "ExecutorSettings":
        if self.model_provider == "roy_ai_gateway":
            if self.gateway_api_key is None:
                raise ValueError("Gateway mode requires a dedicated PENTAGON gateway credential.")
            if self.gateway_model_name != "local/qwen2.5:0.5b":
                raise ValueError("Gateway model alias is not in the current PENTAGON allowlist.")
        return self

    @field_validator("worker_instance_id")
    @classmethod
    def validate_instance_id(cls, value: str) -> str:
        value = value.strip()
        if not 3 <= len(value) <= 120:
            raise ValueError("Worker instance ID must contain 3–120 characters.")
        return value
