import json

import httpx
import pytest

from pentagon.executor.provider import GatewayProvider, OllamaProvider, ProviderError


@pytest.mark.asyncio
async def test_ollama_provider_requests_json_without_tools_and_redacts_secrets() -> None:
    observed: dict[str, object] = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        observed["path"] = request.url.path
        body = json.loads((await request.aread()).decode("utf-8"))
        observed["body"] = body
        content = json.dumps(
            {
                "summary": "A safe summary.",
                "findings": ["Do not disclose ptw_ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789."],
                "recommendations": ["Rotate api_key=super-secret-value."],
                "limitations": "",
            }
        )
        return httpx.Response(
            200,
            json={
                "message": {"content": content},
                "prompt_eval_count": 12,
                "eval_count": 34,
                "total_duration": 6_000_000,
            },
        )

    provider = OllamaProvider(
        base_url="http://ollama.test:11434",
        model_name="test-model",
        transport=httpx.MockTransport(handler),
    )
    output = await provider.generate({"instruction": "Prepare an analysis."})

    body = observed["body"]
    assert observed["path"] == "/api/chat"
    assert isinstance(body, dict)
    assert body["model"] == "test-model"
    assert body["format"] == "json"
    assert body["stream"] is False
    assert body["options"]["num_predict"] == 1024
    assert "tools" not in body
    assert output["summary"] == "A safe summary."
    assert output["provider"] == "ollama"
    assert output["model"] == "test-model"
    assert output["usage"] == {"prompt_tokens": 12, "completion_tokens": 34}
    assert output["latency_ms"] == 6
    assert "[REDACTED_WORKER_CREDENTIAL]" in output["findings"][0]
    assert "api_key=[REDACTED]" in output["recommendations"][0]


@pytest.mark.asyncio
async def test_ollama_provider_rejects_unstructured_model_output() -> None:
    async def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"message": {"content": "not-json"}})

    provider = OllamaProvider(
        base_url="http://ollama.test:11434",
        model_name="test-model",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(ProviderError) as error:
        await provider.generate({"instruction": "Prepare an analysis."})
    assert error.value.code == "model_invalid_response"
    assert error.value.retryable is False


@pytest.mark.asyncio
async def test_ollama_provider_marks_rate_limit_as_retryable() -> None:
    async def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(429)

    provider = OllamaProvider(
        base_url="http://ollama.test:11434",
        model_name="test-model",
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(ProviderError) as error:
        await provider.generate({"instruction": "Prepare an analysis."})
    assert error.value.code == "model_rate_limited"
    assert error.value.retryable is True


@pytest.mark.asyncio
async def test_ollama_provider_bounds_utf8_and_escaped_output_size() -> None:
    oversized = {
        "summary": "東京\\\\\"" * 800,
        "findings": ["研究\\\\分析" * 125 for _ in range(20)],
        "recommendations": ["審査\\\\判断" * 125 for _ in range(20)],
        "limitations": "候補\\\\確認" * 125,
    }

    async def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={"message": {"content": json.dumps(oversized)}},
        )

    provider = OllamaProvider(
        base_url="http://ollama.test:11434",
        model_name="test-model",
        transport=httpx.MockTransport(handler),
    )
    output = await provider.generate({"instruction": "Prepare an analysis."})

    encoded = json.dumps(output, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    assert len(encoded) <= 24 * 1024


@pytest.mark.asyncio
async def test_gateway_provider_uses_fixed_chat_contract_and_hides_credentials() -> None:
    observed: dict[str, object] = {}
    api_key = "local-pentagon-key-" + ("x" * 40)

    async def handler(request: httpx.Request) -> httpx.Response:
        observed["url"] = str(request.url)
        observed["authorization"] = request.headers.get("authorization")
        observed["body"] = json.loads((await request.aread()).decode("utf-8"))
        result = {
            "summary": "Gateway returned a bounded advisory.",
            "findings": ["One synthetic finding."],
            "recommendations": ["One synthetic recommendation."],
            "limitations": "Synthetic test only.",
        }
        return httpx.Response(
            200,
            json={
                "id": "chatcmpl-test",
                "object": "chat.completion",
                "model": "local/qwen2.5:0.5b",
                "choices": [
                    {"index": 0, "message": {"role": "assistant", "content": json.dumps(result)}}
                ],
                "usage": {"prompt_tokens": 41, "completion_tokens": 37, "total_tokens": 78},
            },
        )

    provider = GatewayProvider(
        base_url="http://roy-ai-gateway:8080",
        model_name="local/qwen2.5:0.5b",
        api_key=api_key,
        timeout_seconds=15,
        max_output_tokens=256,
        transport=httpx.MockTransport(handler),
    )
    output = await provider.generate(
        {"instruction": "Prepare a synthetic test.", "note": "api_key=hidden-value"}
    )

    assert observed["url"] == "http://roy-ai-gateway:8080/v1/chat/completions"
    assert observed["authorization"] == f"Bearer {api_key}"
    body = observed["body"]
    assert isinstance(body, dict)
    assert body["model"] == "local/qwen2.5:0.5b"
    assert body["stream"] is False
    assert body["max_tokens"] == 256
    assert body["temperature"] == 0.1
    assert "tools" not in body
    assert "api_key=[REDACTED]" in body["messages"][1]["content"]
    assert api_key not in body["messages"][1]["content"]
    assert output["provider"] == "roy-ai-gateway"
    assert output["model"] == "local/qwen2.5:0.5b"
    assert output["usage"] == {"prompt_tokens": 41, "completion_tokens": 37}
    assert output["summary"] == "Gateway returned a bounded advisory."


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("status", "expected_code", "retryable"),
    [
        (401, "gateway_authentication_failed", False),
        (403, "gateway_policy_rejected", False),
        (413, "gateway_prompt_too_large", False),
        (429, "gateway_rate_limited", True),
        (502, "gateway_unavailable", True),
    ],
)
async def test_gateway_provider_maps_gateway_statuses(
    status: int, expected_code: str, retryable: bool
) -> None:
    async def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(status)

    provider = GatewayProvider(
        base_url="http://roy-ai-gateway:8080",
        model_name="local/qwen2.5:0.5b",
        api_key="local-pentagon-key-" + ("x" * 40),
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(ProviderError) as error:
        await provider.generate({"instruction": "Synthetic request."})

    assert error.value.code == expected_code
    assert error.value.retryable is retryable


@pytest.mark.asyncio
async def test_gateway_provider_rejects_oversized_prompt_before_network_call() -> None:
    calls = 0

    async def handler(_: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        return httpx.Response(200)

    provider = GatewayProvider(
        base_url="http://roy-ai-gateway:8080",
        model_name="local/qwen2.5:0.5b",
        api_key="local-pentagon-key-" + ("x" * 40),
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(ProviderError) as error:
        await provider.generate({"payload": "x" * 13_000})

    assert error.value.code == "gateway_prompt_too_large"
    assert calls == 0


@pytest.mark.asyncio
async def test_gateway_provider_rejects_missing_usage_metadata() -> None:
    result = {
        "summary": "A safe summary.",
        "findings": [],
        "recommendations": [],
        "limitations": "",
    }

    async def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {"index": 0, "message": {"role": "assistant", "content": json.dumps(result)}}
                ],
            },
        )

    provider = GatewayProvider(
        base_url="http://roy-ai-gateway:8080",
        model_name="local/qwen2.5:0.5b",
        api_key="local-pentagon-key-" + ("x" * 40),
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(ProviderError) as error:
        await provider.generate({"instruction": "Synthetic request."})

    assert error.value.code == "gateway_invalid_response"
    assert error.value.retryable is False



@pytest.mark.asyncio
async def test_gateway_provider_bounds_streamed_response_body() -> None:
    async def handler(_: httpx.Request) -> httpx.Response:
        return httpx.Response(200, content=b"x" * (64 * 1024 + 1))

    provider = GatewayProvider(
        base_url="http://roy-ai-gateway:8080",
        model_name="local/qwen2.5:0.5b",
        api_key="local-pentagon-key-" + ("x" * 40),
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(ProviderError) as error:
        await provider.generate({"instruction": "Synthetic request."})

    assert error.value.code == "gateway_response_too_large"
    assert error.value.retryable is False


@pytest.mark.asyncio
async def test_gateway_provider_maps_connect_timeout() -> None:
    async def handler(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("synthetic timeout")

    provider = GatewayProvider(
        base_url="http://roy-ai-gateway:8080",
        model_name="local/qwen2.5:0.5b",
        api_key="local-pentagon-key-" + ("x" * 40),
        transport=httpx.MockTransport(handler),
    )
    with pytest.raises(ProviderError) as error:
        await provider.generate({"instruction": "Synthetic request."})

    assert error.value.code == "gateway_timeout"
    assert error.value.retryable is True
