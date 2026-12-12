import asyncio
import ctypes
import json
import os
import resource
import signal
import sys
import tempfile
from collections.abc import Sequence
from contextlib import suppress
from functools import partial
from typing import Any

from pentagon.executor.provider import ProviderError
from pentagon.executor.settings import ExecutorSettings

_MAX_INPUT_BYTES = 40 * 1024
_MAX_OUTPUT_BYTES = 28 * 1024
_TERMINATE_GRACE_SECONDS = 2


def protect_worker_process() -> None:
    """Prevent same-UID child processes from inspecting the credential-bearing parent."""
    if not sys.platform.startswith("linux"):
        raise RuntimeError("The restricted worker process boundary requires Linux.")

    libc = ctypes.CDLL(None, use_errno=True)
    # PR_SET_DUMPABLE=4. A failure must stop the worker rather than weaken isolation.
    if libc.prctl(ctypes.c_int(4), ctypes.c_ulong(0), 0, 0, 0) != 0:
        error_number = ctypes.get_errno()
        raise OSError(error_number, "Unable to disable worker process inspection.")


def _apply_child_limits(
    *,
    memory_mb: int,
    cpu_seconds: int,
    max_processes: int,
    max_open_files: int,
) -> None:
    """Apply irreversible limits in the child immediately before exec."""
    if not sys.platform.startswith("linux"):
        raise RuntimeError("The restricted worker process boundary requires Linux.")

    resource.setrlimit(
        resource.RLIMIT_AS,
        (memory_mb * 1024 * 1024, memory_mb * 1024 * 1024),
    )
    resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 1))
    resource.setrlimit(resource.RLIMIT_NPROC, (max_processes, max_processes))
    resource.setrlimit(resource.RLIMIT_NOFILE, (max_open_files, max_open_files))
    resource.setrlimit(resource.RLIMIT_FSIZE, (0, 0))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.umask(0o077)

    libc = ctypes.CDLL(None, use_errno=True)
    # PR_SET_NO_NEW_PRIVS=38. The child cannot gain privileges through exec.
    if libc.prctl(ctypes.c_int(38), ctypes.c_ulong(1), 0, 0, 0) != 0:
        error_number = ctypes.get_errno()
        raise OSError(error_number, "Unable to set no-new-privileges for run process.")


async def _terminate_process_group(process: asyncio.subprocess.Process) -> None:
    if process.returncode is not None:
        return

    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    except PermissionError:
        with suppress(ProcessLookupError):
            process.kill()

    try:
        await asyncio.wait_for(process.wait(), timeout=_TERMINATE_GRACE_SECONDS)
        return
    except asyncio.TimeoutError:
        pass

    try:
        os.killpg(process.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    except PermissionError:
        with suppress(ProcessLookupError):
            process.kill()
    await process.wait()


class DisposableRunExecutor:
    """Execute one fixed advisory operation in a short-lived, resource-limited process.

    The child receives only the task payload and model endpoint configuration. It never
    receives the control-plane credential or API client headers. This is process-level
    containment inside the already restricted worker container, not a hostile-code VM.
    """

    def __init__(
        self,
        settings: ExecutorSettings,
        *,
        command: Sequence[str] | None = None,
    ) -> None:
        self.settings = settings
        self.command = tuple(
            command or (sys.executable, "-m", "pentagon.executor.run_child")
        )

    def _child_environment(self, temporary_directory: str) -> dict[str, str]:
        return {
            "PATH": "/usr/local/bin:/usr/bin:/bin",
            "HOME": temporary_directory,
            "TMPDIR": temporary_directory,
            "LANG": "C.UTF-8",
            "LC_ALL": "C.UTF-8",
            "PYTHONUNBUFFERED": "1",
            "PYTHONDONTWRITEBYTECODE": "1",
            "PENTAGON_SANDBOX_MODEL_BASE_URL": self.settings.model_base_url,
            "PENTAGON_SANDBOX_MODEL_NAME": self.settings.model_name,
            "PENTAGON_SANDBOX_REQUEST_TIMEOUT_SECONDS": str(
                self.settings.request_timeout_seconds
            ),
            "PENTAGON_SANDBOX_MAX_OUTPUT_TOKENS": str(self.settings.max_output_tokens),
        }

    async def generate(self, input_payload: dict[str, object]) -> dict[str, object]:
        try:
            request_bytes = json.dumps(
                {"input_payload": input_payload},
                ensure_ascii=False,
                separators=(",", ":"),
                allow_nan=False,
            ).encode("utf-8")
        except (TypeError, ValueError):
            raise ProviderError("invalid_run_payload", False) from None

        if len(request_bytes) > _MAX_INPUT_BYTES:
            raise ProviderError("sandbox_input_too_large", False)

        process: asyncio.subprocess.Process | None = None
        with tempfile.TemporaryDirectory(prefix="pentagon-run-") as temporary_directory:
            try:
                process = await asyncio.create_subprocess_exec(
                    *self.command,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.DEVNULL,
                    cwd=temporary_directory,
                    env=self._child_environment(temporary_directory),
                    close_fds=True,
                    start_new_session=True,
                    preexec_fn=partial(
                        _apply_child_limits,
                        memory_mb=self.settings.sandbox_memory_mb,
                        cpu_seconds=self.settings.sandbox_cpu_seconds,
                        max_processes=self.settings.sandbox_max_processes,
                        max_open_files=self.settings.sandbox_max_open_files,
                    ),
                )
                stdout, _ = await asyncio.wait_for(
                    process.communicate(request_bytes),
                    timeout=self.settings.request_timeout_seconds + 10,
                )
            except asyncio.TimeoutError:
                if process is not None:
                    await _terminate_process_group(process)
                raise ProviderError("sandbox_timeout", True) from None
            except asyncio.CancelledError:
                if process is not None:
                    await asyncio.shield(_terminate_process_group(process))
                raise
            except (OSError, ValueError, RuntimeError):
                if process is not None:
                    await _terminate_process_group(process)
                raise ProviderError("sandbox_unavailable", False) from None
            finally:
                if process is not None and process.returncode is None:
                    await asyncio.shield(_terminate_process_group(process))

        if len(stdout) > _MAX_OUTPUT_BYTES:
            raise ProviderError("sandbox_output_too_large", False)
        if process is None or process.returncode != 0:
            raise ProviderError("sandbox_process_failed", False)

        try:
            response: Any = json.loads(stdout)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise ProviderError("sandbox_invalid_response", False) from None
        if not isinstance(response, dict):
            raise ProviderError("sandbox_invalid_response", False)

        if response.get("ok") is False:
            code = response.get("code")
            retryable = response.get("retryable", False)
            if (
                not isinstance(code, str)
                or not code.replace("_", "").isalnum()
                or not isinstance(retryable, bool)
            ):
                raise ProviderError("sandbox_invalid_response", False)
            raise ProviderError(code[:80], retryable)

        output = response.get("output")
        if not isinstance(output, dict):
            raise ProviderError("sandbox_invalid_response", False)
        return output
