import pytest
from pydantic import ValidationError

from pentagon.executor.settings import ExecutorSettings


def _worker_token() -> str:
    return "ptw_" + ("w" * 48)


def test_gateway_mode_requires_a_dedicated_application_key() -> None:
    with pytest.raises(ValidationError):
        ExecutorSettings(
            worker_token=_worker_token(),
            model_provider="roy_ai_gateway",
        )


def test_gateway_mode_accepts_internal_http_endpoint_and_current_allowlisted_alias() -> None:
    settings = ExecutorSettings(
        worker_token=_worker_token(),
        model_provider="roy_ai_gateway",
        gateway_base_url="http://roy-ai-gateway:8080",
        gateway_api_key="local-pentagon-key-" + ("x" * 40),
        gateway_model_name="local/qwen2.5:0.5b",
    )

    assert settings.model_provider == "roy_ai_gateway"
    assert settings.gateway_base_url == "http://roy-ai-gateway:8080"
    assert settings.gateway_max_output_tokens == 256
    assert settings.gateway_api_key is not None
    assert settings.gateway_api_key.get_secret_value().startswith("local-pentagon-key-")


def test_gateway_mode_rejects_non_tls_remote_endpoint() -> None:
    with pytest.raises(ValidationError):
        ExecutorSettings(
            worker_token=_worker_token(),
            model_provider="roy_ai_gateway",
            gateway_base_url="http://gateway.example.com:8080",
            gateway_api_key="local-pentagon-key-" + ("x" * 40),
        )


def test_gateway_mode_rejects_unregistered_model_alias() -> None:
    with pytest.raises(ValidationError):
        ExecutorSettings(
            worker_token=_worker_token(),
            model_provider="roy_ai_gateway",
            gateway_api_key="local-pentagon-key-" + ("x" * 40),
            gateway_model_name="openai/default",
        )


def test_gateway_mode_accepts_remote_https_endpoint() -> None:
    settings = ExecutorSettings(
        worker_token=_worker_token(),
        model_provider="roy_ai_gateway",
        gateway_base_url="https://roy-ai-gateway-staging.up.railway.app",
        gateway_api_key="local-pentagon-key-" + ("x" * 40),
    )

    assert settings.gateway_base_url.startswith("https://")



def test_ollama_mode_tolerates_an_empty_optional_gateway_key() -> None:
    settings = ExecutorSettings(
        worker_token=_worker_token(),
        model_provider="ollama",
        gateway_api_key="",
    )

    assert settings.model_provider == "ollama"
    assert settings.gateway_api_key is None



def test_gateway_mode_rejects_malformed_port() -> None:
    with pytest.raises(ValidationError):
        ExecutorSettings(
            worker_token=_worker_token(),
            model_provider="roy_ai_gateway",
            gateway_base_url="http://roy-ai-gateway:not-a-port",
            gateway_api_key="local-pentagon-key-" + ("x" * 40),
        )
