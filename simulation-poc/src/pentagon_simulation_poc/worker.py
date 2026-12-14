"""Isolated Mesa worker; control-plane credentials stay in the parent process."""

from __future__ import annotations

import asyncio
import json
import os
import signal
import socket
import sys
from typing import Any

import httpx

HEARTBEAT_SECONDS = 20
CLAIM_IDLE_SECONDS = 3
MAX_CHILD_OUTPUT_BYTES = 512 * 1024


class MesaWorker:
    def __init__(
        self,
        *,
        base_url: str,
        worker_token: str,
        worker_instance_id: str,
    ) -> None:
        self.worker_instance_id = worker_instance_id
        self.client = httpx.AsyncClient(
            base_url=base_url.rstrip("/"),
            headers={"X-Pentagon-Worker-Token": worker_token},
            timeout=httpx.Timeout(15.0, connect=5.0),
            trust_env=False,
        )

    async def close(self) -> None:
        await self.client.aclose()

    async def _post(self, path: str, payload: dict[str, object]) -> dict[str, Any]:
        response = await self.client.post(path, json=payload)
        response.raise_for_status()
        data = response.json()
        if not isinstance(data, dict):
            raise RuntimeError("Control plane returned an invalid response envelope.")
        return data

    def _lease_payload(self, run: dict[str, Any]) -> dict[str, object]:
        return {
            "worker_instance_id": self.worker_instance_id,
            "lease_token": run["lease_token"],
            "lease_generation": run["lease_generation"],
        }

    async def _heartbeat_loop(
        self,
        run: dict[str, Any],
        process: asyncio.subprocess.Process,
    ) -> str | None:
        lease = self._lease_payload(run)
        while process.returncode is None:
            await asyncio.sleep(HEARTBEAT_SECONDS)
            if process.returncode is not None:
                return None
            try:
                response = await self._post(
                    f"/api/v1/foresight/worker/runs/{run['id']}/heartbeat",
                    lease,
                )
            except (httpx.HTTPError, RuntimeError):
                await self._terminate_child(process)
                return "lease_lost"
            if response.get("cancel_requested") is True:
                await self._terminate_child(process)
                return "cancelled"
        return None

    @staticmethod
    async def _terminate_child(process: asyncio.subprocess.Process) -> None:
        if process.returncode is not None:
            return
        try:
            os.killpg(process.pid, signal.SIGTERM)
        except ProcessLookupError:
            return
        try:
            await asyncio.wait_for(process.wait(), timeout=3)
        except TimeoutError:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            await process.wait()

    async def _start_child(self) -> asyncio.subprocess.Process:
        # No API token, proxy configuration or other parent-process secrets are
        # inherited by the deterministic model process.
        safe_env = {
            "PATH": os.environ.get("PATH", "/usr/local/bin:/usr/bin:/bin"),
            "HOME": "/tmp",
            "PYTHONUNBUFFERED": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
        }
        return await asyncio.create_subprocess_exec(
            sys.executable,
            "-m",
            "pentagon_simulation_poc.worker_child",
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
            env=safe_env,
            start_new_session=True,
            preexec_fn=_apply_child_limits,
        )

    async def process_run(self, run: dict[str, Any]) -> None:
        lease = self._lease_payload(run)
        run_id = run["id"]
        try:
            await self._post(f"/api/v1/foresight/worker/runs/{run_id}/start", lease)
        except httpx.HTTPStatusError as error:
            if error.response.status_code != 409:
                raise
            heartbeat = await self._post(
                f"/api/v1/foresight/worker/runs/{run_id}/heartbeat",
                lease,
            )
            if heartbeat.get("cancel_requested") is True:
                await self._post(
                    f"/api/v1/foresight/worker/runs/{run_id}/cancelled",
                    lease,
                )
                return
            raise
        process = await self._start_child()
        heartbeat = asyncio.create_task(self._heartbeat_loop(run, process))
        request = {
            "scenario": run["scenario_type"],
            "steps": run["steps"],
            "seed": run["seed"],
        }
        try:
            stdout, stderr = await asyncio.wait_for(
                process.communicate(json.dumps(request, allow_nan=False).encode("utf-8")),
                timeout=600,
            )
        except TimeoutError:
            await self._terminate_child(process)
            heartbeat.cancel()
            await asyncio.gather(heartbeat, return_exceptions=True)
            await self._post(
                f"/api/v1/foresight/worker/runs/{run_id}/fail",
                {
                    **lease,
                    "error_code": "simulation_timeout",
                    "message": "The isolated Mesa process exceeded its wall-clock limit.",
                    "retryable": False,
                },
            )
            return

        heartbeat_state = await heartbeat
        if heartbeat_state == "cancelled":
            await self._post(f"/api/v1/foresight/worker/runs/{run_id}/cancelled", lease)
            return
        if heartbeat_state == "lease_lost":
            return
        if process.returncode != 0:
            message = stderr.decode("utf-8", errors="replace")[-1000:]
            await self._post(
                f"/api/v1/foresight/worker/runs/{run_id}/fail",
                {
                    **lease,
                    "error_code": "mesa_process_failed",
                    "message": message or "The isolated Mesa process failed.",
                    "retryable": False,
                },
            )
            return
        if len(stdout) > MAX_CHILD_OUTPUT_BYTES:
            await self._post(
                f"/api/v1/foresight/worker/runs/{run_id}/fail",
                {
                    **lease,
                    "error_code": "result_too_large",
                    "message": "The Mesa result exceeded the output size limit.",
                    "retryable": False,
                },
            )
            return
        try:
            envelope = json.loads(stdout)
            if (
                not isinstance(envelope, dict)
                or envelope.get("ok") is not True
                or not isinstance(envelope.get("result"), dict)
            ):
                raise ValueError("Invalid child result envelope.")
            result = envelope["result"]
        except (UnicodeDecodeError, json.JSONDecodeError, ValueError):
            await self._post(
                f"/api/v1/foresight/worker/runs/{run_id}/fail",
                {
                    **lease,
                    "error_code": "invalid_child_output",
                    "message": "The Mesa child returned an invalid result envelope.",
                    "retryable": False,
                },
            )
            return

        await self._post(
            f"/api/v1/foresight/worker/runs/{run_id}/complete",
            {**lease, "result_payload": result},
        )

    async def run_forever(self) -> None:
        while True:
            try:
                response = await self._post(
                    "/api/v1/foresight/worker/claim",
                    {"worker_instance_id": self.worker_instance_id, "lease_seconds": 60},
                )
                run = response.get("run")
                if not isinstance(run, dict):
                    await asyncio.sleep(CLAIM_IDLE_SECONDS)
                    continue
                await self.process_run(run)
            except asyncio.CancelledError:
                raise
            except httpx.HTTPError:
                await asyncio.sleep(CLAIM_IDLE_SECONDS)
            except Exception:
                # Do not log the worker credential, manifest or simulation output.
                await asyncio.sleep(CLAIM_IDLE_SECONDS)


def _apply_child_limits() -> None:
    import resource

    resource.setrlimit(resource.RLIMIT_CPU, (600, 600))
    resource.setrlimit(resource.RLIMIT_FSIZE, (1024 * 1024, 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_NOFILE, (64, 64))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))


async def _main() -> None:
    base_url = os.environ.get("PENTAGON_SIMULATION_API_BASE_URL", "").strip()
    token = os.environ.get("PENTAGON_SIMULATION_WORKER_TOKEN", "").strip()
    instance_id = os.environ.get("PENTAGON_SIMULATION_WORKER_ID", "").strip()
    if not base_url or not token.startswith("ptw_"):
        raise RuntimeError("Simulation worker API URL and worker token are required.")
    if not instance_id:
        instance_id = f"mesa-{socket.gethostname()}"[:120]
    worker = MesaWorker(
        base_url=base_url,
        worker_token=token,
        worker_instance_id=instance_id,
    )
    try:
        await worker.run_forever()
    finally:
        await worker.close()


if __name__ == "__main__":
    asyncio.run(_main())
