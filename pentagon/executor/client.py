import httpx


class ControlPlaneError(RuntimeError):
    def __init__(self, status_code: int | None, code: str) -> None:
        super().__init__(code)
        self.status_code = status_code
        self.code = code


class ControlPlaneClient:
    def __init__(
        self,
        *,
        base_url: str,
        worker_token: str,
        timeout_seconds: int = 15,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.client = httpx.AsyncClient(
            timeout=timeout_seconds,
            trust_env=False,
            headers={"X-Pentagon-Worker-Token": worker_token},
        )

    async def close(self) -> None:
        await self.client.aclose()

    async def request(
        self,
        method: str,
        path: str,
        payload: dict[str, object] | None = None,
    ) -> dict[str, object]:
        try:
            response = await self.client.request(
                method,
                self.base_url + "/" + path.lstrip("/"),
                json=payload,
            )
        except httpx.TimeoutException:
            raise ControlPlaneError(None, "control_plane_timeout") from None
        except httpx.RequestError:
            raise ControlPlaneError(None, "control_plane_unavailable") from None

        if not response.is_success:
            raise ControlPlaneError(response.status_code, "control_plane_rejected_request")
        try:
            body = response.json()
        except ValueError:
            raise ControlPlaneError(response.status_code, "control_plane_invalid_response") from None
        if not isinstance(body, dict):
            raise ControlPlaneError(response.status_code, "control_plane_invalid_response")
        return body

    async def claim(self, worker_instance_id: str) -> dict[str, object] | None:
        body = await self.request(
            "POST",
            "/runtime/claim",
            {"worker_instance_id": worker_instance_id, "lease_seconds": 60},
        )
        run = body.get("run")
        if run is None:
            return None
        if not isinstance(run, dict):
            raise ControlPlaneError(200, "control_plane_invalid_claim")
        return run

    async def start(self, run_id: str, lease: dict[str, object]) -> None:
        await self.request("POST", f"/runtime/runs/{run_id}/start", lease)

    async def heartbeat(self, run_id: str, lease: dict[str, object]) -> bool:
        body = await self.request("POST", f"/runtime/runs/{run_id}/heartbeat", lease)
        return bool(body.get("cancel_requested", True))

    async def complete(
        self,
        run_id: str,
        lease: dict[str, object],
        output: dict[str, object],
    ) -> None:
        await self.request(
            "POST",
            f"/runtime/runs/{run_id}/complete",
            {**lease, "output_payload": output},
        )

    async def fail(
        self,
        run_id: str,
        lease: dict[str, object],
        *,
        error_code: str,
        message: str,
        retryable: bool,
    ) -> None:
        await self.request(
            "POST",
            f"/runtime/runs/{run_id}/fail",
            {
                **lease,
                "error_code": error_code,
                "message": message,
                "retryable": retryable,
            },
        )
