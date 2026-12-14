import asyncio
import json
import os
import sys
from typing import Any

from pentagon.executor.provider import OllamaProvider, ProviderError

_MAX_INPUT_BYTES = 40 * 1024


def _reject_json_constant(value: str) -> None:
    raise ValueError(f"Invalid JSON constant: {value}")


def _emit(response: dict[str, object]) -> None:
    sys.stdout.write(
        json.dumps(
            response,
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
    )
    sys.stdout.flush()


async def _run() -> int:
    raw = sys.stdin.buffer.read(_MAX_INPUT_BYTES + 1)
    if len(raw) > _MAX_INPUT_BYTES:
        _emit({"ok": False, "code": "sandbox_input_too_large", "retryable": False})
        return 0

    try:
        envelope: Any = json.loads(raw, parse_constant=_reject_json_constant)
        if not isinstance(envelope, dict) or not isinstance(envelope.get("input_payload"), dict):
            raise ValueError("Invalid run envelope.")

        base_url = os.environ["PENTAGON_SANDBOX_MODEL_BASE_URL"]
        model_name = os.environ["PENTAGON_SANDBOX_MODEL_NAME"]
        timeout_seconds = int(os.environ["PENTAGON_SANDBOX_REQUEST_TIMEOUT_SECONDS"])
        max_output_tokens = int(os.environ["PENTAGON_SANDBOX_MAX_OUTPUT_TOKENS"])
        provider = OllamaProvider(
            base_url=base_url,
            model_name=model_name,
            timeout_seconds=timeout_seconds,
            max_output_tokens=max_output_tokens,
        )
        output = await provider.generate(envelope["input_payload"])
        _emit({"ok": True, "output": output})
        return 0
    except ProviderError as error:
        _emit({"ok": False, "code": error.code, "retryable": error.retryable})
        return 0
    except Exception:
        _emit({"ok": False, "code": "sandbox_child_failed", "retryable": False})
        return 0


def main() -> None:
    raise SystemExit(asyncio.run(_run()))


if __name__ == "__main__":
    main()
