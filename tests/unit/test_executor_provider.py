import json

import httpx
import pytest

from pentagon.executor.provider import OllamaProvider, ProviderError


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
