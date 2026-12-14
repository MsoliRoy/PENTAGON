import hashlib
import json
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.governance.approval_models import ApprovalRequest
from pentagon.runtime.budget_service import settle_run_tokens
from pentagon.runtime.models import AgentRun, AgentRunEvent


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


def run_input_hash(task_id: UUID, agent_id: UUID, payload: dict[str, object]) -> str:
    return digest_json(
        {
            "task_id": str(task_id),
            "agent_id": str(agent_id),
            "input_payload": payload,
        }
    )


def approval_payload_for_run(run: AgentRun) -> dict[str, object]:
    return {
        "run_id": str(run.id),
        "task_id": str(run.task_id),
        "agent_id": str(run.agent_id),
        "input_hash": run.input_hash,
        "tool_grants_snapshot": [],
    }


async def record_run_event(
    session: AsyncSession,
    run: AgentRun,
    *,
    event_type: str,
    actor_user_id: UUID | None = None,
    worker_credential_id: UUID | None = None,
    worker_instance_id: str | None = None,
    metadata: dict[str, object] | None = None,
) -> None:
    session.add(
        AgentRunEvent(
            organisation_id=run.organisation_id,
            workspace_id=run.workspace_id,
            run_id=run.id,
            actor_user_id=actor_user_id,
            worker_credential_id=worker_credential_id,
            worker_instance_id=worker_instance_id,
            event_type=event_type,
            metadata_json=metadata or {},
        )
    )


async def sync_run_for_approval(
    session: AsyncSession,
    approval_request: ApprovalRequest,
    *,
    actor_user_id: UUID | None,
) -> None:
    if approval_request.action_key == "foresight.simulation.run":
        from pentagon.foresight.service import sync_simulation_run_for_approval

        await sync_simulation_run_for_approval(
            session,
            approval_request,
            actor_user_id=actor_user_id,
        )
        return
    if approval_request.action_key != "agent.run.execute" or approval_request.resource_type != "agent_run":
        return
    run = await session.scalar(
        select(AgentRun)
        .where(
            AgentRun.id == approval_request.resource_id,
            AgentRun.approval_request_id == approval_request.id,
            AgentRun.organisation_id == approval_request.organisation_id,
            AgentRun.workspace_id == approval_request.workspace_id,
        )
        .with_for_update()
    )
    if run is None or run.status in {"succeeded", "failed", "cancelled"}:
        return

    now = datetime.now(UTC)
    if approval_request.status == "approved":
        if run.status != "awaiting_approval":
            return
        run.status = "queued"
        run.next_attempt_at = now
        run.hard_deadline_at = now + timedelta(seconds=run.max_runtime_seconds)
        run.completed_at = None
        event_type = "agent_run.approved_and_queued"
    elif approval_request.status in {"rejected", "cancelled", "expired"}:
        if run.status in {"awaiting_approval", "queued"}:
            run.status = "cancelled"
            run.completed_at = now
            await settle_run_tokens(session, run_id=run.id, attempt_count=run.attempt_count, release=run.attempt_count == 0, now=now)
            run.worker_credential_id = None
            run.worker_instance_id = None
            run.lease_token_hash = None
            run.lease_expires_at = None
            run.heartbeat_at = None
            event_type = "agent_run.approval_closed"
        else:
            run.cancel_requested_at = run.cancel_requested_at or now
            event_type = "agent_run.approval_revoked_during_run"
    else:
        return

    await record_run_event(
        session,
        run,
        event_type=event_type,
        actor_user_id=actor_user_id,
        metadata={"approval_status": approval_request.status},
    )
