import asyncio
from datetime import UTC, datetime, timedelta

import pytest

from pentagon.executor.settings import ExecutorSettings
from pentagon.executor.worker import AdvisoryWorker


class FakeControlPlane:
    def __init__(self, *, cancel_on_heartbeat: bool = False) -> None:
        self.cancel_on_heartbeat = cancel_on_heartbeat
        self.started = False
        self.completed: dict[str, object] | None = None
        self.failed: dict[str, object] | None = None
        self.heartbeat_calls = 0

    async def start(self, run_id: str, lease: dict[str, object]) -> None:
        self.started = True

    async def heartbeat(self, run_id: str, lease: dict[str, object]) -> bool:
        self.heartbeat_calls += 1
        return self.cancel_on_heartbeat

    async def complete(
        self,
        run_id: str,
        lease: dict[str, object],
        output: dict[str, object],
    ) -> None:
        required = ("provider", "model", "usage", "latency_ms")
        if any(key not in output for key in required):
            raise AssertionError("Completed worker result must include provider usage metadata.")
        self.completed = output

    async def fail(
        self,
        run_id: str,
        lease: dict[str, object],
        *,
        error_code: str,
        message: str,
        retryable: bool,
    ) -> None:
        self.failed = {
            "error_code": error_code,
            "message": message,
            "retryable": retryable,
        }


class ImmediateProvider:
    async def generate(self, input_payload: dict[str, object]) -> dict[str, object]:
        return {
            "summary": "Advisory result",
            "findings": ["One finding"],
            "recommendations": ["One recommendation"],
            "limitations": "",
            "provider": "ollama",
            "model": "qwen2.5:0.5b",
            "usage": {"prompt_tokens": 18, "completion_tokens": 31},
            "latency_ms": 850,
        }


class BlockingProvider:
    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.cancelled = False

    async def generate(self, input_payload: dict[str, object]) -> dict[str, object]:
        self.started.set()
        try:
            await asyncio.Event().wait()
        except asyncio.CancelledError:
            self.cancelled = True
            raise
        return {}


def make_run() -> dict[str, object]:
    deadline = datetime.now(UTC) + timedelta(seconds=30)
    return {
        "id": "f36f4f8d-65df-4c59-a45c-9d9d4d7e1f10",
        "lease_token": "lease-token-" + ("x" * 40),
        "input_payload": {"instruction": "Prepare a concise, bounded advisory."},
        "hard_deadline_at": deadline.isoformat(),
    }


@pytest.mark.asyncio
async def test_worker_starts_and_completes_with_structured_advisory_output() -> None:
    settings = ExecutorSettings(worker_token="ptw_" + ("w" * 48))
    control_plane = FakeControlPlane()
    worker = AdvisoryWorker(
        settings=settings,
        client=control_plane,
        provider=ImmediateProvider(),
    )

    await worker._process_run(make_run())

    assert control_plane.started is True
    assert control_plane.completed is not None
    assert control_plane.completed["summary"] == "Advisory result"
    assert control_plane.failed is None


@pytest.mark.asyncio
async def test_worker_cancels_model_task_when_lease_heartbeat_requests_stop() -> None:
    settings = ExecutorSettings(worker_token="ptw_" + ("w" * 48))
    settings = settings.model_copy(update={"heartbeat_interval_seconds": 0})
    control_plane = FakeControlPlane(cancel_on_heartbeat=True)
    provider = BlockingProvider()
    worker = AdvisoryWorker(
        settings=settings,
        client=control_plane,
        provider=provider,
    )

    task = asyncio.create_task(worker._process_run(make_run()))
    await asyncio.wait_for(provider.started.wait(), timeout=1)
    await asyncio.wait_for(task, timeout=1)

    assert control_plane.heartbeat_calls >= 1
    assert provider.cancelled is True
    assert control_plane.completed is None
    assert control_plane.failed is None
