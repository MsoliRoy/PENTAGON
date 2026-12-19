import asyncio
import json
import os
import sys
import time

import pytest

from pentagon.executor.isolation import DisposableRunExecutor
from pentagon.executor.provider import ProviderError
from pentagon.executor.settings import ExecutorSettings


def make_settings() -> ExecutorSettings:
    return ExecutorSettings(worker_token="ptw_" + ("w" * 48))


@pytest.mark.asyncio
async def test_production_child_module_executes_one_shot_ollama_request() -> None:
    async def handle_ollama(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            await reader.readline()
            headers: dict[str, str] = {}
            while True:
                line = await reader.readline()
                if line in {b"\r\n", b"\n", b""}:
                    break
                name, separator, value = line.decode("latin-1").partition(":")
                if separator:
                    headers[name.strip().lower()] = value.strip()

            request_size = int(headers.get("content-length", "0"))
            request_body = json.loads(await reader.readexactly(request_size))
            assert request_body["model"] == "qwen2.5:0.5b"
            assert "tools" not in request_body

            model_result = {
                "summary": "Disposable child process completed the advisory request.",
                "findings": ["The model endpoint was reached from the one-shot process."],
                "recommendations": ["Keep this worker advisory-only."],
                "limitations": "",
            }
            response_body = json.dumps(
                {
                    "message": {"content": json.dumps(model_result)},
                    "prompt_eval_count": 12,
                    "eval_count": 15,
                    "total_duration": 1_230_000,
                }
            ).encode("utf-8")
            writer.write(
                b"HTTP/1.1 200 OK\r\n"
                b"Content-Type: application/json\r\n"
                + f"Content-Length: {len(response_body)}\r\n".encode("ascii")
                + b"Connection: close\r\n\r\n"
                + response_body
            )
            await writer.drain()
        finally:
            writer.close()
            await writer.wait_closed()

    server = await asyncio.start_server(handle_ollama, "127.0.0.1", 0)
    try:
        address = server.sockets[0].getsockname()
        settings = make_settings().model_copy(
            update={"model_base_url": f"http://127.0.0.1:{address[1]}"}
        )
        executor = DisposableRunExecutor(settings)
        async with server:
            output = await executor.generate(
                {"instruction": "Prepare a concise, source-aware advisory."}
            )
    finally:
        server.close()
        await server.wait_closed()

    assert output["summary"] == "Disposable child process completed the advisory request."
    assert output["provider"] == "ollama"
    assert output["model"] == "qwen2.5:0.5b"
    assert output["usage"] == {"prompt_tokens": 12, "completion_tokens": 15}


@pytest.mark.asyncio
async def test_disposable_child_gets_limits_and_no_control_plane_credential() -> None:
    command = [
        sys.executable,
        "-c",
        (
            "import json,os,resource; "
            "status=open('/proc/self/status',encoding='utf-8').read(); "
            "line=next(x for x in status.splitlines() if x.startswith('NoNewPrivs:')); "
            "print(json.dumps({'ok':True,'output':{"
            "'token_present':bool(os.getenv('PENTAGON_WORKER_TOKEN')),"
            "'api_url_present':bool(os.getenv('PENTAGON_API_BASE_URL')),"
            "'gateway_key_present':bool(os.getenv('PENTAGON_GATEWAY_API_KEY')),"
            "'no_new_privileges':line.split(':',1)[1].strip(),"
            "'memory':resource.getrlimit(resource.RLIMIT_AS)[0],"
            "'file_size':resource.getrlimit(resource.RLIMIT_FSIZE)[0],"
            "'cwd':os.getcwd()}}))"
        ),
    ]
    executor = DisposableRunExecutor(make_settings(), command=command)

    output = await executor.generate({"instruction": "Prepare a bounded note."})

    assert output["token_present"] is False
    assert output["api_url_present"] is False
    assert output["gateway_key_present"] is False
    assert output["no_new_privileges"] == "1"
    assert output["memory"] == 512 * 1024 * 1024
    assert output["file_size"] == 0
    assert str(output["cwd"]).startswith("/tmp/pentagon-run-")
    assert not os.path.exists(str(output["cwd"]))


@pytest.mark.asyncio
async def test_disposable_child_output_is_size_bounded() -> None:
    command = [
        sys.executable,
        "-c",
        "import sys; sys.stdout.write('x' * (40 * 1024))",
    ]
    executor = DisposableRunExecutor(make_settings(), command=command)

    with pytest.raises(ProviderError, match="sandbox_output_too_large"):
        await executor.generate({"instruction": "test"})


@pytest.mark.asyncio
async def test_cancelling_disposable_run_terminates_the_child_process() -> None:
    command = [sys.executable, "-c", "import time; time.sleep(60)"]
    executor = DisposableRunExecutor(make_settings(), command=command)

    task = asyncio.create_task(executor.generate({"instruction": "long operation"}))
    await asyncio.sleep(0.15)
    started_at = time.monotonic()
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await asyncio.wait_for(task, timeout=3)

    assert time.monotonic() - started_at < 3
