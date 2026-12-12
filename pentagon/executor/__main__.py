import asyncio
import logging

from pydantic import ValidationError

from pentagon.executor.client import ControlPlaneClient
from pentagon.executor.provider import OllamaProvider
from pentagon.executor.settings import ExecutorSettings
from pentagon.executor.worker import AdvisoryWorker


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    try:
        settings = ExecutorSettings()
    except ValidationError:
        logging.critical(
            "Worker configuration is invalid. Set the scoped worker token and endpoint settings."
        )
        raise SystemExit(2) from None

    client = ControlPlaneClient(
        base_url=settings.api_base_url,
        worker_token=settings.worker_token.get_secret_value(),
        timeout_seconds=15,
    )
    provider = OllamaProvider(
        base_url=settings.model_base_url,
        model_name=settings.model_name,
        timeout_seconds=settings.request_timeout_seconds,
        max_output_tokens=settings.max_output_tokens,
    )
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
