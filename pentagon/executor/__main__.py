import asyncio
import logging
import os

from pydantic import ValidationError

from pentagon.core.logging import configure_logging
from pentagon.executor.client import ControlPlaneClient
from pentagon.executor.isolation import DisposableRunExecutor, protect_worker_process
from pentagon.executor.provider import GatewayProvider
from pentagon.executor.settings import ExecutorSettings
from pentagon.executor.worker import AdvisoryWorker


def main() -> None:
    configure_logging(service="pentagon-advisory-worker")
    try:
        settings = ExecutorSettings()
    except ValidationError:
        logging.critical(
            "Worker configuration is invalid. Set the scoped worker token and endpoint settings."
        )
        raise SystemExit(2) from None

    try:
        protect_worker_process()
    except (OSError, RuntimeError):
        logging.critical("Unable to protect worker process credentials; refusing to start.")
        raise SystemExit(2) from None

    # The API credential remains only in the parent client's memory and is never inherited
    # by the disposable run process.
    os.environ.pop("PENTAGON_WORKER_TOKEN", None)
    os.environ.pop("PENTAGON_GATEWAY_API_KEY", None)

    client = ControlPlaneClient(
        base_url=settings.api_base_url,
        worker_token=settings.worker_token.get_secret_value(),
        timeout_seconds=15,
    )
    if settings.model_provider == "roy_ai_gateway":
        if settings.gateway_api_key is None:
            logging.critical("Gateway credential is missing; refusing to start.")
            raise SystemExit(2)
        provider = GatewayProvider(
            base_url=settings.gateway_base_url,
            model_name=settings.gateway_model_name,
            api_key=settings.gateway_api_key.get_secret_value(),
            timeout_seconds=settings.request_timeout_seconds,
            max_output_tokens=settings.gateway_max_output_tokens,
        )
    else:
        provider = DisposableRunExecutor(settings)
    worker = AdvisoryWorker(settings=settings, client=client, provider=provider)

    async def serve() -> None:
        try:
            await worker.run_forever()
        finally:
            await client.close()

    try:
        asyncio.run(serve())
    except KeyboardInterrupt:
        logging.info("advisory_worker_stopped")


if __name__ == "__main__":
    main()
