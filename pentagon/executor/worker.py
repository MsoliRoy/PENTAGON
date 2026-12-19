import asyncio
import logging
from contextlib import suppress
from datetime import UTC, datetime

from pentagon.executor.client import ControlPlaneClient, ControlPlaneError
from pentagon.executor.provider import ModelProvider, ProviderError
from pentagon.executor.settings import ExecutorSettings

logger = logging.getLogger("pentagon.executor")


def _remaining_seconds(deadline_value: object) -> float:
    if not isinstance(deadline_value, str):
        return 0.0
    try:
        parsed = datetime.fromisoformat(deadline_value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=UTC)
        return max(0.0, (parsed - datetime.now(UTC)).total_seconds())
    except ValueError:
        return 0.0


class AdvisoryWorker:
    def __init__(
        self,
        *,
        settings: ExecutorSettings,
        client: ControlPlaneClient,
        provider: ModelProvider,
    ) -> None:
        self.settings = settings
        self.client = client
        self.provider = provider

    async def run_forever(self) -> None:
        logger.info("advisory_worker_started instance=%s", self.settings.worker_instance_id)
        while True:
            try:
                run = await self.client.claim(self.settings.worker_instance_id)
            except ControlPlaneError as error:
                logger.warning(
                    "worker_claim_failed code=%s status=%s",
                    error.code,
                    error.status_code,
                )
                await asyncio.sleep(self.settings.poll_interval_seconds)
                continue

            if run is None:
                await asyncio.sleep(self.settings.poll_interval_seconds)
                continue
            await self._process_run(run)

    async def _process_run(self, run: dict[str, object]) -> None:
        run_id = run.get("id")
        lease_token = run.get("lease_token")
        if not isinstance(run_id, str) or not isinstance(lease_token, str):
            logger.error("worker_claim_invalid_shape")
            return

        lease: dict[str, object] = {
            "worker_instance_id": self.settings.worker_instance_id,
            "lease_token": lease_token,
        }
        try:
            await self.client.start(run_id, lease)
        except ControlPlaneError as error:
            logger.warning(
                "worker_start_rejected run=%s code=%s status=%s",
                run_id,
                error.code,
                error.status_code,
            )
            return

        raw_input = run.get("input_payload", {})
        if not isinstance(raw_input, dict):
            await self._fail(run_id, lease, "invalid_run_payload", False)
            return

        stop_event = asyncio.Event()
        stop_reason = {"value": ""}
        heartbeat_task = asyncio.create_task(
            self._heartbeat_loop(run_id, lease, stop_event, stop_reason)
        )
        model_task = asyncio.create_task(self.provider.generate(raw_input))
        stop_waiter = asyncio.create_task(stop_event.wait())
        timeout = _remaining_seconds(run.get("hard_deadline_at"))

        try:
            if timeout <= 0:
                done: set[asyncio.Task[object]] = set()
            else:
                done, _ = await asyncio.wait(
                    {model_task, stop_waiter},
                    timeout=timeout,
                    return_when=asyncio.FIRST_COMPLETED,
                )

            if model_task in done:
                try:
                    output = model_task.result()
                except ProviderError as error:
                    await self._fail(run_id, lease, error.code, error.retryable)
                    return
                except Exception:
                    await self._fail(run_id, lease, "model_execution_failed", False)
                    return

                if not stop_event.is_set():
                    try:
                        await self.client.complete(run_id, lease, output)
                    except ControlPlaneError as error:
                        logger.warning(
                            "worker_completion_rejected run=%s code=%s status=%s",
                            run_id,
                            error.code,
                            error.status_code,
                        )
                    else:
                        logger.info("worker_run_completed run=%s", run_id)
                return

            if stop_event.is_set():
                logger.info(
                    "worker_run_stopped run=%s reason=%s",
                    run_id,
                    stop_reason["value"] or "control_signal",
                )
                return

            await self._fail(run_id, lease, "run_deadline_exceeded", False)
        finally:
            for task in (model_task, stop_waiter, heartbeat_task):
                if not task.done():
                    task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

    async def _heartbeat_loop(
        self,
        run_id: str,
        lease: dict[str, object],
        stop_event: asyncio.Event,
        stop_reason: dict[str, str],
    ) -> None:
        while True:
            await asyncio.sleep(self.settings.heartbeat_interval_seconds)
            try:
                cancellation_requested = await self.client.heartbeat(run_id, lease)
            except ControlPlaneError:
                stop_reason["value"] = "lease_or_control_plane_lost"
                stop_event.set()
                return
            if cancellation_requested:
                stop_reason["value"] = "cancelled_or_authority_revoked"
                stop_event.set()
                return

    async def _fail(
        self,
        run_id: str,
        lease: dict[str, object],
        error_code: str,
        retryable: bool,
    ) -> None:
        safe_messages = {
            "invalid_run_payload": "Run input could not be processed.",
            "model_timeout": "The model provider timed out.",
            "model_unavailable": "The model provider is unavailable.",
            "model_rate_limited": "The model provider rate-limited this request.",
            "model_provider_unavailable": "The model provider is unavailable.",
            "model_request_rejected": "The model provider rejected the request.",
            "model_invalid_response": "The model returned an invalid advisory response.",
            "model_execution_failed": "The advisory model operation failed.",
            "gateway_timeout": "The Roy AI Gateway request timed out.",
            "gateway_unavailable": "The Roy AI Gateway is unavailable.",
            "gateway_authentication_failed": "The Roy AI Gateway rejected the application credential.",
            "gateway_policy_rejected": "The Roy AI Gateway rejected the application policy request.",
            "gateway_rate_limited": "The Roy AI Gateway rate-limited this request.",
            "gateway_request_rejected": "The Roy AI Gateway rejected the request.",
            "gateway_invalid_response": "The Roy AI Gateway returned an invalid advisory response.",
            "gateway_invalid_usage": "The Roy AI Gateway returned invalid usage metadata.",
            "gateway_prompt_too_large": "The advisory input exceeds the Roy AI Gateway prompt limit.",
            "gateway_response_too_large": "The Roy AI Gateway response exceeds the worker limit.",
            "sandbox_timeout": "The disposable run process exceeded its time limit.",
            "sandbox_unavailable": "The disposable run process could not be initialized safely.",
            "sandbox_process_failed": "The disposable run process exited unexpectedly.",
            "sandbox_invalid_response": "The disposable run process returned an invalid result.",
            "sandbox_input_too_large": "The run input exceeds the isolated process limit.",
            "sandbox_output_too_large": "The isolated process output exceeds the result limit.",
            "sandbox_child_failed": "The isolated advisory operation failed.",
            "run_deadline_exceeded": "The run exceeded its hard execution deadline.",
        }
        message = safe_messages.get(error_code, "The advisory model operation failed.")
        try:
            await self.client.fail(
                run_id,
                lease,
                error_code=error_code,
                message=message,
                retryable=retryable,
            )
        except ControlPlaneError as error:
            logger.warning(
                "worker_failure_report_rejected run=%s code=%s status=%s",
                run_id,
                error.code,
                error.status_code,
            )
        else:
            logger.info("worker_run_failed run=%s code=%s retryable=%s", run_id, error_code, retryable)
