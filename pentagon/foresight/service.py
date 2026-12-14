import hashlib
import json
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.foresight.models import SimulationRun, SimulationRunEvent
from pentagon.governance.approval_models import ApprovalRequest


def canonical_json(value: object) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    )


def digest_json(value: object) -> str:
    return hashlib.sha256(canonical_json(value).encode("utf-8")).hexdigest()


def simulation_approval_payload(run: SimulationRun) -> dict[str, object]:
    return {
        "run_id": str(run.id),
        "scenario_id": str(run.scenario_id),
        "scenario_version_id": str(run.scenario_version_id),
        "scenario_type": run.scenario_type,
        "manifest_hash": run.manifest_hash,
        "seed": run.seed,
        "steps": run.steps,
    }


async def append_simulation_event(
    session: AsyncSession,
    run: SimulationRun,
    *,
    event_type: str,
    payload: dict[str, object] | None = None,
    attempt_generation: int | None = None,
    provider_event_id: str | None = None,
) -> SimulationRunEvent:
    run.event_sequence += 1
    event = SimulationRunEvent(
        organisation_id=run.organisation_id,
        workspace_id=run.workspace_id,
        run_id=run.id,
        attempt_generation=(
            run.lease_generation if attempt_generation is None else attempt_generation
        ),
        sequence=run.event_sequence,
        event_type=event_type,
        payload=payload or {},
        provider_event_id=provider_event_id,
    )
    session.add(event)
    return event


async def sync_simulation_run_for_approval(
    session: AsyncSession,
    approval_request: ApprovalRequest,
    *,
    actor_user_id: UUID | None,
) -> None:
    if (
        approval_request.action_key != "foresight.simulation.run"
        or approval_request.resource_type != "simulation_run"
        or approval_request.resource_id is None
    ):
        return

    run = await session.scalar(
        select(SimulationRun)
        .where(
            SimulationRun.id == approval_request.resource_id,
            SimulationRun.approval_request_id == approval_request.id,
            SimulationRun.organisation_id == approval_request.organisation_id,
            SimulationRun.workspace_id == approval_request.workspace_id,
        )
        .with_for_update()
    )
    if run is None or run.status in {"completed", "failed", "cancelled"}:
        return

    now = datetime.now(UTC)
    if approval_request.status == "approved":
        if run.status != "awaiting_approval":
            return
        run.status = "queued"
        await append_simulation_event(
            session,
            run,
            event_type="simulation_run.approved_and_queued",
            payload={"approval_request_id": str(approval_request.id)},
        )
    elif approval_request.status in {"rejected", "cancelled", "expired"}:
        if run.status in {"awaiting_approval", "queued"}:
            run.status = "cancelled"
            run.completed_at = now
            await append_simulation_event(
                session,
                run,
                event_type="simulation_run.approval_closed",
                payload={"approval_status": approval_request.status},
            )
        else:
            run.cancel_requested_at = run.cancel_requested_at or now
            run.status = "cancelling"
            await append_simulation_event(
                session,
                run,
                event_type="simulation_run.approval_revoked",
                payload={"approval_status": approval_request.status},
            )


def validate_result_for_run(
    run: SimulationRun,
    payload: dict[str, object],
) -> str:
    try:
        rendered = canonical_json(payload)
    except (TypeError, ValueError):
        raise ValueError("Simulation result must be strict JSON.") from None
    if len(rendered.encode("utf-8")) > 512 * 1024:
        raise ValueError("Simulation result exceeds the 512 KiB limit.")

    engine = payload.get("engine")
    execution = payload.get("execution")
    if (
        payload.get("schema_version") != "1.0"
        or payload.get("scenario_id") != run.scenario_type
        or not isinstance(engine, dict)
        or engine.get("name") != "Mesa"
        or engine.get("version") != "3.5.4"
        or not isinstance(execution, dict)
        or execution.get("status") != "completed"
        or execution.get("seed") != run.seed
        or execution.get("steps") != run.steps
        or not isinstance(payload.get("assumptions"), dict)
        or payload["assumptions"].get("data_type") != "synthetic"
        or not isinstance(payload.get("history"), list)
        or len(payload["history"]) != run.steps + 1
        or not isinstance(payload.get("final_metrics"), dict)
        or not isinstance(payload.get("limitations"), list)
        or not payload["limitations"]
        or any(not isinstance(item, str) or not item for item in payload["limitations"])
    ):
        raise ValueError("Simulation result does not match the approved run manifest.")

    return hashlib.sha256(rendered.encode("utf-8")).hexdigest()
