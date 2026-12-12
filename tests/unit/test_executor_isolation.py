import asyncio
import json
import sys
import time

import pytest

from pentagon.executor.isolation import DisposableRunExecutor
from pentagon.executor.provider import ProviderError
from pentagon.executor.settings import ExecutorSettings


def make_settings() -> ExecutorSettings:
    return ExecutorSettings(worker_token="ptw_" + ("w" * 48))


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
    assert output["no_new_privileges"] == "1"
    assert output["memory"] == 512 * 1024 * 1024
    assert output["file_size"] == 0
    assert str(output["cwd"]).startswith("/tmp/pentagon-run-")
    assert not __import__("os").path.exists(str(output["cwd"]))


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
