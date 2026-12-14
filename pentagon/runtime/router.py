import hashlib
import hmac
import re
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, status
from sqlalchemy import or_, select, text, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.core.database import get_session
from pentagon.core.request_context import RequestContext
from pentagon.governance.approval_models import ApprovalRequest, PolicyRule
from pentagon.governance.service import record_event
from pentagon.identity.dependencies import require_permission
from pentagon.runtime.budget_service import (
    TokenBudgetExceeded,
    get_workspace_budget,
    reserve_run_tokens,
    settle_run_tokens,
    update_workspace_budget,
)
from pentagon.runtime.models import AgentRun, AgentRunEvent, ModelUsageEvent, WorkerCredential
from pentagon.runtime.schemas import (
    AgentRunCreate,
    AgentRunEventRead,
    AgentRunRead,
    ModelUsageEventRead,
    WorkerClaimedRun,
    WorkerClaimRequest,
    WorkerClaimResponse,
    WorkerCompleteRequest,
    WorkerCredentialCreate,
    WorkerCredentialCreated,
    WorkerCredentialRead,
    WorkerCredentialUpdate,
    WorkerFailRequest,
    WorkerHeartbeatResponse,
    WorkerLeaseRequest,
    WorkerPrincipal,
    WorkspaceTokenBudgetRead,
    WorkspaceTokenBudgetUpdate,
)
from pentagon.runtime.service import (
    approval_payload_for_run,
    canonical_json,
    digest_json,
    record_run_event,
    run_input_hash,
    sync_run_for_approval,
)
from pentagon.work.models import Agent, Objective, Task

router = APIRouter(tags=["agent runtime"])


def _sanitize_error_message(message: str) -> str:
    value = re.sub(
        r"(?i)(authorization\s*:\s*bearer\s+)[A-Za-z0-9._~+/-]+=*",
        r"\1[REDACTED]",
        message,
    )
    value = re.sub(r"ptw_[A-Za-z0-9_-]{20,}", "[REDACTED_WORKER_CREDENTIAL]", value)
    value = re.sub(
        r"(?i)\b(api[_-]?key|access[_-]?token|refresh[_-]?token|password|secret)\b\s*[:=]\s*[^\s,;]+",
        r"\1=[REDACTED]",
        value,
    )
    return value[:1000]


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _clear_lease(run: AgentRun) -> None:
    run.worker_credential_id = None
    run.worker_instance_id = None
    run.lease_token_hash = None
    run.lease_expires_at = None
    run.heartbeat_at = None


async def get_worker_principal(
    token: str | None = Header(default=None, alias="X-Pentagon-Worker-Token"),
    session: AsyncSession = Depends(get_session),
) -> WorkerPrincipal:
    if not token or not token.startswith("ptw_"):
        raise HTTPException(status_code=401, detail="Worker authentication required.")
    token_hash = _token_hash(token)
    result = await session.execute(
        text(
            "SELECT id, organisation_id, workspace_id, is_active, worker_kind "
            "FROM public.lookup_worker_credential(:token_hash)"
        ),
        {"token_hash": token_hash},
    )
    row = result.mappings().first()
    if row is None or not row["is_active"]:
        raise HTTPException(status_code=401, detail="Invalid or revoked worker credential.")

    await session.execute(
        text("SELECT set_config('app.organisation_id', :value, true)"),
        {"value": str(row["organisation_id"])},
    )
    await session.execute(
        text("SELECT set_config('app.workspace_id', :value, true)"),
        {"value": str(row["workspace_id"])},
    )
    await session.execute(
        update(WorkerCredential)
        .where(
            WorkerCredential.id == row["id"],
            WorkerCredential.organisation_id == row["organisation_id"],
            WorkerCredential.workspace_id == row["workspace_id"],
            WorkerCredential.is_active.is_(True),
        )
        .values(last_used_at=datetime.now(UTC))
    )
    return WorkerPrincipal(
        credential_id=row["id"],
        organisation_id=row["organisation_id"],
        workspace_id=row["workspace_id"],
        worker_kind=row["worker_kind"],
    )


async def _validate_run_authority(
    session: AsyncSession,
    run: AgentRun,
    *,
    now: datetime,
) -> tuple[bool, str | None]:
    if run.hard_deadline_at <= now:
        return False, "hard_deadline_expired"
    if run.approval_request_id is None:
        return False, "approval_missing"
    approval = await session.scalar(
        select(ApprovalRequest).where(
            ApprovalRequest.id == run.approval_request_id,
            ApprovalRequest.organisation_id == run.organisation_id,
            ApprovalRequest.workspace_id == run.workspace_id,
        )
    )
    if approval is None:
        return False, "approval_missing"
    if approval.expires_at <= now and approval.status in {"pending", "approved"}:
        approval.status = "expired"
        approval.resolved_at = now
        await sync_run_for_approval(session, approval, actor_user_id=None)
        await record_run_event(
            session,
            run,
            event_type="agent_run.approval_expired",
            metadata={"approval_request_id": str(approval.id)},
        )
        return False, "approval_expired"
    if approval.status != "approved":
        return False, "approval_missing_or_not_approved"
    policy = await session.scalar(
        select(PolicyRule).where(
            PolicyRule.id == approval.policy_rule_id,
            PolicyRule.organisation_id == run.organisation_id,
            PolicyRule.workspace_id == run.workspace_id,
        )
    )
    if (
        policy is None
        or not policy.enabled
        or policy.effect != "require_approval"
        or approval.action_key != "agent.run.execute"
    ):
        return False, "governing_policy_inactive"
    if approval.resource_type != "agent_run" or approval.resource_id != run.id:
        return False, "approval_resource_mismatch"
    expected = approval_payload_for_run(run)
    if approval.action_payload != expected or digest_json(approval.action_payload) != approval.payload_hash:
        return False, "approval_payload_integrity_failed"
    if run_input_hash(run.task_id, run.agent_id, run.input_payload) != run.input_hash:
        return False, "run_input_integrity_failed"

    agent = await session.scalar(
        select(Agent).where(
            Agent.id == run.agent_id,
            Agent.organisation_id == run.organisation_id,
            Agent.workspace_id == run.workspace_id,
        )
    )
    if agent is None or agent.status != "active" or agent.execution_mode != "advisory" or agent.tool_grants != []:
        return False, "agent_not_eligible"
    task = await session.scalar(
        select(Task).where(
            Task.id == run.task_id,
            Task.organisation_id == run.organisation_id,
            Task.workspace_id == run.workspace_id,
        )
    )
    if (
        task is None
        or task.assigned_agent_id != agent.id
        or task.status in {"completed", "cancelled"}
    ):
        return False, "task_assignment_or_state_changed"
    objective = await session.scalar(
        select(Objective).where(
            Objective.id == task.objective_id,
            Objective.organisation_id == run.organisation_id,
            Objective.workspace_id == run.workspace_id,
        )
    )
    if objective is None or objective.status != "active":
        return False, "objective_not_active"
    return True, None


async def _get_owned_lease(
    session: AsyncSession,
    principal: WorkerPrincipal,
    run_id: UUID,
    payload: WorkerLeaseRequest,
) -> AgentRun:
    run = await session.scalar(
        select(AgentRun)
        .where(
            AgentRun.id == run_id,
            AgentRun.organisation_id == principal.organisation_id,
            AgentRun.workspace_id == principal.workspace_id,
        )
        .with_for_update()
    )
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    if principal.worker_kind != "advisory":
        raise HTTPException(status_code=403, detail="An advisory worker credential is required.")
    if (
        run.worker_credential_id != principal.credential_id
        or run.worker_instance_id != payload.worker_instance_id
        or run.lease_token_hash is None
        or not hmac.compare_digest(run.lease_token_hash, _token_hash(payload.lease_token))
    ):
        raise HTTPException(status_code=409, detail="Worker lease is not owned by this instance.")
    if run.lease_expires_at is None or run.lease_expires_at <= datetime.now(UTC):
        raise HTTPException(status_code=409, detail="Worker lease has expired.")
    if run.status not in {"claimed", "running"}:
        raise HTTPException(status_code=409, detail=f"Run is already {run.status}.")
    return run


@router.post(
    "/runtime/workers",
    response_model=WorkerCredentialCreated,
    status_code=status.HTTP_201_CREATED,
)
async def create_worker_credential(
    payload: WorkerCredentialCreate,
    context: RequestContext = Depends(require_permission("agent.run.worker_manage")),
    session: AsyncSession = Depends(get_session),
) -> WorkerCredentialCreated:
    token = "ptw_" + secrets.token_urlsafe(36)
    credential = WorkerCredential(
        organisation_id=context.organisation_id,
        workspace_id=context.workspace_id,
        created_by=context.user_id,
        name=payload.name.strip(),
        token_hash=_token_hash(token),
        worker_kind="advisory",
        is_active=True,
    )
    session.add(credential)
    await session.flush()
    await record_event(
        session,
        context,
        event_type="worker_credential.created",
        resource_type="worker_credential",
        resource_id=credential.id,
        metadata={"name": credential.name},
    )
    await session.refresh(credential)
    response = WorkerCredentialCreated(
        id=credential.id,
        name=credential.name,
        is_active=credential.is_active,
        last_used_at=credential.last_used_at,
        created_at=credential.created_at,
        token=token,
        worker_kind=credential.worker_kind,
    )
    await session.commit()
    return response


@router.get("/runtime/workers", response_model=list[WorkerCredentialRead])
async def list_worker_credentials(
    context: RequestContext = Depends(require_permission("agent.run.worker_manage")),
    session: AsyncSession = Depends(get_session),
) -> list[WorkerCredentialRead]:
    credentials = list(
        (
            await session.scalars(
                select(WorkerCredential)
                .where(
                    WorkerCredential.organisation_id == context.organisation_id,
                    WorkerCredential.workspace_id == context.workspace_id,
                    WorkerCredential.worker_kind == "advisory",
                )
                .order_by(WorkerCredential.created_at.desc())
            )
        ).all()
    )
    return [
        WorkerCredentialRead(
            id=item.id,
            name=item.name,
            is_active=item.is_active,
            last_used_at=item.last_used_at,
            created_at=item.created_at,
            worker_kind=item.worker_kind,
        )
        for item in credentials
    ]


@router.patch("/runtime/workers/{credential_id}", response_model=WorkerCredentialRead)
async def update_worker_credential(
    credential_id: UUID,
    payload: WorkerCredentialUpdate,
    context: RequestContext = Depends(require_permission("agent.run.worker_manage")),
    session: AsyncSession = Depends(get_session),
) -> WorkerCredentialRead:
    credential = await session.scalar(
        select(WorkerCredential).where(
            WorkerCredential.id == credential_id,
            WorkerCredential.organisation_id == context.organisation_id,
            WorkerCredential.workspace_id == context.workspace_id,
            WorkerCredential.worker_kind == "advisory",
        )
    )
    if credential is None:
        raise HTTPException(status_code=404, detail="Worker credential not found.")
    credential.is_active = payload.is_active
    await record_event(
        session,
        context,
        event_type="worker_credential.activated" if payload.is_active else "worker_credential.revoked",
        resource_type="worker_credential",
        resource_id=credential.id,
        metadata={"is_active": payload.is_active},
    )
    await session.flush()
    await session.refresh(credential)
    response = WorkerCredentialRead(
        id=credential.id,
        name=credential.name,
        is_active=credential.is_active,
        last_used_at=credential.last_used_at,
        created_at=credential.created_at,
        worker_kind=credential.worker_kind,
    )
    await session.commit()
    return response


@router.post("/runtime/runs", response_model=AgentRunRead, status_code=status.HTTP_201_CREATED)
async def create_agent_run(
    payload: AgentRunCreate,
    context: RequestContext = Depends(require_permission("agent.run.request")),
    session: AsyncSession = Depends(get_session),
) -> AgentRunRead:
    input_hash = run_input_hash(payload.task_id, payload.agent_id, payload.input_payload)
    existing = await session.scalar(
        select(AgentRun).where(
            AgentRun.organisation_id == context.organisation_id,
            AgentRun.workspace_id == context.workspace_id,
            AgentRun.idempotency_key == payload.idempotency_key,
        )
    )
    if existing is not None:
        if (
            existing.input_hash != input_hash
            or existing.task_id != payload.task_id
            or existing.agent_id != payload.agent_id
        ):
            raise HTTPException(status_code=409, detail="Idempotency key was already used for a different run request.")
        return existing

    task = await session.scalar(
        select(Task).where(
            Task.id == payload.task_id,
            Task.organisation_id == context.organisation_id,
            Task.workspace_id == context.workspace_id,
        )
    )
    agent = await session.scalar(
        select(Agent).where(
            Agent.id == payload.agent_id,
            Agent.organisation_id == context.organisation_id,
            Agent.workspace_id == context.workspace_id,
        )
    )
    if task is None or agent is None:
        raise HTTPException(status_code=404, detail="Task or agent not found in this workspace.")
    if (
        agent.status != "active"
        or agent.execution_mode != "advisory"
        or agent.tool_grants != []
        or task.assigned_agent_id != agent.id
        or task.status in {"completed", "cancelled"}
    ):
        raise HTTPException(status_code=409, detail="Task assignment or agent registry state is not eligible for a run.")
    objective = await session.scalar(
        select(Objective).where(
            Objective.id == task.objective_id,
            Objective.organisation_id == context.organisation_id,
            Objective.workspace_id == context.workspace_id,
        )
    )
    if objective is None or objective.status != "active":
        raise HTTPException(status_code=409, detail="The task's objective must be active before a run can be requested.")

    policy = await session.scalar(
        select(PolicyRule).where(
            PolicyRule.organisation_id == context.organisation_id,
            PolicyRule.workspace_id == context.workspace_id,
            PolicyRule.action_key == "agent.run.execute",
            PolicyRule.enabled.is_(True),
        )
    )
    if policy is None:
        raise HTTPException(status_code=403, detail="No enabled agent.run.execute policy exists; execution is denied.")
    if policy.effect == "deny":
        await record_event(
            session,
            context,
            event_type="policy.action.denied",
            resource_type="policy_rule",
            resource_id=policy.id,
            metadata={"action_key": "agent.run.execute", "reason": "explicit_deny"},
        )
        await session.commit()
        raise HTTPException(status_code=403, detail="Policy explicitly denies agent runs.")
    try:
        payload_size = len(canonical_json(payload.input_payload).encode("utf-8"))
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Run input must be strict JSON.") from None
    if payload_size > 32768:
        raise HTTPException(status_code=413, detail="Run input exceeds the 32 KiB limit.")

    now = datetime.now(UTC)
    run = AgentRun(
        organisation_id=context.organisation_id,
        workspace_id=context.workspace_id,
        task_id=task.id,
        agent_id=agent.id,
        requested_by=context.user_id,
        idempotency_key=payload.idempotency_key,
        status="awaiting_approval",
        input_payload=payload.input_payload,
        input_hash=input_hash,
        attempt_count=0,
        max_attempts=3,
        max_runtime_seconds=900,
        hard_deadline_at=now + timedelta(seconds=900),
    )
    session.add(run)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=409, detail="A run with this idempotency key already exists.") from None

    try:
        await reserve_run_tokens(
            session,
            organisation_id=context.organisation_id,
            workspace_id=context.workspace_id,
            run_id=run.id,
            payload_size_bytes=payload_size,
            max_attempts=run.max_attempts,
        )
    except TokenBudgetExceeded as error:
        await session.rollback()
        raise HTTPException(
            status_code=429,
            detail="The workspace monthly token budget is exhausted or fully reserved.",
            headers={"Retry-After": str(error.retry_after_seconds)},
        ) from None

    approval_action_payload = {
        "run_id": str(run.id),
        "task_id": str(task.id),
        "agent_id": str(agent.id),
        "input_hash": input_hash,
        "tool_grants_snapshot": [],
    }
    approval = ApprovalRequest(
        organisation_id=context.organisation_id,
        workspace_id=context.workspace_id,
        policy_rule_id=policy.id,
        requested_by=context.user_id,
        action_key="agent.run.execute",
        resource_type="agent_run",
        resource_id=run.id,
        title=f"Execute {agent.name} for task: {task.title}",
        reason="Authorise a bounded advisory agent run for the assigned workspace task.",
        action_payload=approval_action_payload,
        payload_hash=digest_json(approval_action_payload),
        risk_level=policy.risk_level,
        required_approvals=policy.required_approvals,
        approver_roles_snapshot=policy.approver_roles,
        allow_requester_approval_snapshot=policy.allow_requester_approval,
        status="pending",
        expires_at=now + timedelta(minutes=policy.approval_ttl_minutes),
    )
    session.add(approval)
    await session.flush()
    run.approval_request_id = approval.id
    await record_run_event(
        session,
        run,
        event_type="agent_run.requested",
        actor_user_id=context.user_id,
        metadata={"approval_request_id": str(approval.id), "input_hash": input_hash},
    )
    await record_event(
        session,
        context,
        event_type="approval.requested",
        resource_type="approval_request",
        resource_id=approval.id,
        metadata={
            "action_key": approval.action_key,
            "risk_level": approval.risk_level,
            "required_approvals": approval.required_approvals,
            "payload_hash": approval.payload_hash,
        },
    )
    await session.flush()
    await session.refresh(run)
    response = AgentRunRead.model_validate(run)
    await session.commit()
    return response


@router.get("/runtime/usage", response_model=list[ModelUsageEventRead])
async def list_model_usage_events(
    limit: int = Query(default=100, ge=1, le=500),
    context: RequestContext = Depends(require_permission("agent.run.read")),
    session: AsyncSession = Depends(get_session),
) -> list[ModelUsageEvent]:
    statement = (
        select(ModelUsageEvent)
        .where(
            ModelUsageEvent.organisation_id == context.organisation_id,
            ModelUsageEvent.workspace_id == context.workspace_id,
        )
        .order_by(ModelUsageEvent.created_at.desc())
        .limit(limit)
    )
    return list((await session.scalars(statement)).all())


@router.get("/runtime/runs", response_model=list[AgentRunRead])
async def list_agent_runs(
    run_status: str | None = Query(default=None, alias="status", max_length=24),
    limit: int = Query(default=50, ge=1, le=200),
    context: RequestContext = Depends(require_permission("agent.run.read")),
    session: AsyncSession = Depends(get_session),
) -> list[AgentRun]:
    statement = (
        select(AgentRun)
        .where(
            AgentRun.organisation_id == context.organisation_id,
            AgentRun.workspace_id == context.workspace_id,
        )
        .order_by(AgentRun.created_at.desc())
        .limit(limit)
    )
    if run_status:
        statement = statement.where(AgentRun.status == run_status)
    return list((await session.scalars(statement)).all())


@router.get("/runtime/runs/{run_id}/events", response_model=list[AgentRunEventRead])
async def list_agent_run_events(
    run_id: UUID,
    context: RequestContext = Depends(require_permission("agent.run.read")),
    session: AsyncSession = Depends(get_session),
) -> list[AgentRunEvent]:
    run = await session.scalar(
        select(AgentRun.id).where(
            AgentRun.id == run_id,
            AgentRun.organisation_id == context.organisation_id,
            AgentRun.workspace_id == context.workspace_id,
        )
    )
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    events = list(
        (
            await session.scalars(
                select(AgentRunEvent)
                .where(
                    AgentRunEvent.run_id == run_id,
                    AgentRunEvent.organisation_id == context.organisation_id,
                    AgentRunEvent.workspace_id == context.workspace_id,
                )
                .order_by(AgentRunEvent.created_at)
                .limit(200)
            )
        ).all()
    )
    return events


@router.get("/runtime/runs/{run_id}", response_model=AgentRunRead)
async def get_agent_run(
    run_id: UUID,
    context: RequestContext = Depends(require_permission("agent.run.read")),
    session: AsyncSession = Depends(get_session),
) -> AgentRun:
    run = await session.scalar(
        select(AgentRun).where(
            AgentRun.id == run_id,
            AgentRun.organisation_id == context.organisation_id,
            AgentRun.workspace_id == context.workspace_id,
        )
    )
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    return run


@router.post("/runtime/runs/{run_id}/cancel", response_model=AgentRunRead)
async def cancel_agent_run(
    run_id: UUID,
    context: RequestContext = Depends(require_permission("agent.run.cancel")),
    session: AsyncSession = Depends(get_session),
) -> AgentRun:
    run = await session.scalar(
        select(AgentRun)
        .where(
            AgentRun.id == run_id,
            AgentRun.organisation_id == context.organisation_id,
            AgentRun.workspace_id == context.workspace_id,
        )
        .with_for_update()
    )
    if run is None:
        raise HTTPException(status_code=404, detail="Run not found.")
    roles = {context.organisation_role, context.workspace_role}
    if run.requested_by != context.user_id and not roles.intersection({"owner", "admin"}):
        raise HTTPException(status_code=403, detail="Only the requester or an owner/admin can cancel this run.")
    if run.status in {"succeeded", "failed", "cancelled"}:
        raise HTTPException(status_code=409, detail=f"Run is already {run.status}.")
    if run.status in {"awaiting_approval", "queued"}:
        run.status = "cancelled"
        run.completed_at = datetime.now(UTC)
        await settle_run_tokens(session, run_id=run.id, attempt_count=run.attempt_count, release=run.attempt_count == 0)
        if run.status == "cancelled" and run.approval_request_id is not None:
            approval = await session.scalar(
                select(ApprovalRequest)
                .where(
                    ApprovalRequest.id == run.approval_request_id,
                    ApprovalRequest.organisation_id == run.organisation_id,
                    ApprovalRequest.workspace_id == run.workspace_id,
                )
                .with_for_update()
            )
            if approval is not None and approval.status == "pending":
                approval.status = "cancelled"
                approval.resolved_at = datetime.now(UTC)
                await record_event(
                    session,
                    context,
                    event_type="approval.cancelled",
                    resource_type="approval_request",
                    resource_id=approval.id,
                    metadata={"reason": "linked_run_cancelled"},
                )
        await record_run_event(
            session, run, event_type="agent_run.cancelled", actor_user_id=context.user_id
        )
    else:
        run.cancel_requested_at = datetime.now(UTC)
        await record_run_event(
            session, run, event_type="agent_run.cancellation_requested", actor_user_id=context.user_id
        )
    await session.flush()
    await session.refresh(run)
    await session.commit()
    return run


@router.post("/runtime/claim", response_model=WorkerClaimResponse)
async def claim_agent_run(
    payload: WorkerClaimRequest,
    principal: WorkerPrincipal = Depends(get_worker_principal),
    session: AsyncSession = Depends(get_session),
) -> WorkerClaimResponse:
    if principal.worker_kind != "advisory":
        raise HTTPException(status_code=403, detail="An advisory worker credential is required.")
    now = datetime.now(UTC)
    stale_runs = list(
        (
            await session.scalars(
                select(AgentRun)
                .where(
                    AgentRun.organisation_id == principal.organisation_id,
                    AgentRun.workspace_id == principal.workspace_id,
                    AgentRun.status.in_({"claimed", "running"}),
                    AgentRun.lease_expires_at <= now,
                )
                .order_by(AgentRun.lease_expires_at)
                .limit(20)
                .with_for_update(skip_locked=True)
            )
        ).all()
    )
    for stale in stale_runs:
        _clear_lease(stale)
        if stale.cancel_requested_at is not None:
            stale.status = "cancelled"
            stale.completed_at = now
            await settle_run_tokens(session, run_id=stale.id, attempt_count=stale.attempt_count)
            event = "agent_run.cancelled_after_lease_expiry"
        elif stale.attempt_count < stale.max_attempts and stale.hard_deadline_at > now:
            stale.status = "queued"
            stale.next_attempt_at = now + timedelta(seconds=5)
            event = "agent_run.lease_expired_requeued"
        else:
            stale.status = "failed"
            stale.completed_at = now
            stale.last_error_code = "lease_expired"
            stale.last_error_message = "The worker lease expired and the retry budget is exhausted."
            await settle_run_tokens(session, run_id=stale.id, attempt_count=stale.attempt_count)
            event = "agent_run.lease_expired_failed"
        await record_run_event(
            session,
            stale,
            event_type=event,
            worker_credential_id=principal.credential_id,
            metadata={"attempt_count": stale.attempt_count},
        )

    run = await session.scalar(
        select(AgentRun)
        .where(
            AgentRun.organisation_id == principal.organisation_id,
            AgentRun.workspace_id == principal.workspace_id,
            AgentRun.status == "queued",
            AgentRun.hard_deadline_at > now,
            AgentRun.attempt_count < AgentRun.max_attempts,
            or_(AgentRun.next_attempt_at.is_(None), AgentRun.next_attempt_at <= now),
        )
        .order_by(AgentRun.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if run is None:
        await session.commit()
        return WorkerClaimResponse(run=None)

    valid, reason = await _validate_run_authority(session, run, now=now)
    if not valid:
        run.status = "cancelled"
        run.completed_at = now
        run.last_error_code = reason
        run.last_error_message = "The approval, policy, task or agent eligibility check failed before claim."
        await settle_run_tokens(session, run_id=run.id, attempt_count=run.attempt_count)
        await record_run_event(
            session,
            run,
            event_type="agent_run.claim_denied",
            worker_credential_id=principal.credential_id,
            worker_instance_id=payload.worker_instance_id,
            metadata={"reason": reason or "unknown"},
        )
        await session.commit()
        return WorkerClaimResponse(run=None)

    lease_token = secrets.token_urlsafe(40)
    lease_expires_at = min(now + timedelta(seconds=payload.lease_seconds), run.hard_deadline_at)
    run.status = "claimed"
    run.attempt_count += 1
    run.worker_credential_id = principal.credential_id
    run.worker_instance_id = payload.worker_instance_id
    run.lease_token_hash = _token_hash(lease_token)
    run.lease_expires_at = lease_expires_at
    run.heartbeat_at = now
    run.next_attempt_at = None
    await record_run_event(
        session,
        run,
        event_type="agent_run.claimed",
        worker_credential_id=principal.credential_id,
        worker_instance_id=payload.worker_instance_id,
        metadata={"attempt": run.attempt_count, "lease_expires_at": lease_expires_at.isoformat()},
    )
    await session.flush()
    if run.approval_request_id is None:
        raise HTTPException(status_code=409, detail="Approved run is missing its approval reference.")
    response = WorkerClaimedRun(
        id=run.id,
        task_id=run.task_id,
        agent_id=run.agent_id,
        approval_request_id=run.approval_request_id,
        input_payload=run.input_payload,
        input_hash=run.input_hash,
        attempt=run.attempt_count,
        max_attempts=run.max_attempts,
        lease_token=lease_token,
        lease_expires_at=lease_expires_at,
        hard_deadline_at=run.hard_deadline_at,
        tool_grants=[],
    )
    await session.commit()
    return WorkerClaimResponse(run=response)


@router.post("/runtime/runs/{run_id}/start", response_model=AgentRunRead)
async def start_agent_run(
    run_id: UUID,
    payload: WorkerLeaseRequest,
    principal: WorkerPrincipal = Depends(get_worker_principal),
    session: AsyncSession = Depends(get_session),
) -> AgentRun:
    run = await _get_owned_lease(session, principal, run_id, payload)
    if run.status != "claimed":
        raise HTTPException(status_code=409, detail="Only a claimed run can be started.")
    valid, reason = await _validate_run_authority(session, run, now=datetime.now(UTC))
    if not valid:
        run.status = "cancelled"
        run.completed_at = datetime.now(UTC)
        run.last_error_code = reason
        _clear_lease(run)
        await record_run_event(
            session, run, event_type="agent_run.start_denied",
            worker_credential_id=principal.credential_id,
            worker_instance_id=payload.worker_instance_id,
            metadata={"reason": reason or "unknown"},
        )
        await session.flush()
        await session.commit()
        raise HTTPException(status_code=409, detail="The run is no longer authorised to start.")
    run.status = "running"
    run.started_at = datetime.now(UTC)
    run.heartbeat_at = run.started_at
    await record_run_event(
        session, run, event_type="agent_run.started",
        worker_credential_id=principal.credential_id,
        worker_instance_id=payload.worker_instance_id,
    )
    await session.flush()
    await session.refresh(run)
    await session.commit()
    return run


@router.post("/runtime/runs/{run_id}/heartbeat", response_model=WorkerHeartbeatResponse)
async def heartbeat_agent_run(
    run_id: UUID,
    payload: WorkerLeaseRequest,
    principal: WorkerPrincipal = Depends(get_worker_principal),
    session: AsyncSession = Depends(get_session),
) -> WorkerHeartbeatResponse:
    run = await _get_owned_lease(session, principal, run_id, payload)
    now = datetime.now(UTC)
    if run.cancel_requested_at is not None:
        run.status = "cancelled"
        run.completed_at = now
        _clear_lease(run)
        await settle_run_tokens(session, run_id=run.id, attempt_count=run.attempt_count)
        await record_run_event(
            session, run, event_type="agent_run.cancelled_by_worker",
            worker_credential_id=principal.credential_id,
            worker_instance_id=payload.worker_instance_id,
        )
        await session.flush()
        response = WorkerHeartbeatResponse(run_id=run.id, lease_expires_at=now, cancel_requested=True)
        await session.commit()
        return response

    valid, reason = await _validate_run_authority(session, run, now=now)
    if not valid:
        run.status = "cancelled"
        run.completed_at = now
        run.last_error_code = reason
        _clear_lease(run)
        await settle_run_tokens(session, run_id=run.id, attempt_count=run.attempt_count)
        await record_run_event(
            session, run, event_type="agent_run.heartbeat_authority_lost",
            worker_credential_id=principal.credential_id,
            worker_instance_id=payload.worker_instance_id,
            metadata={"reason": reason or "unknown"},
        )
        await session.flush()
        response = WorkerHeartbeatResponse(run_id=run.id, lease_expires_at=now, cancel_requested=True)
        await session.commit()
        return response

    lease_expires_at = min(now + timedelta(seconds=60), run.hard_deadline_at)
    run.lease_expires_at = lease_expires_at
    run.heartbeat_at = now
    await record_run_event(
        session, run, event_type="agent_run.heartbeat",
        worker_credential_id=principal.credential_id,
        worker_instance_id=payload.worker_instance_id,
    )
    await session.commit()
    return WorkerHeartbeatResponse(
        run_id=run.id,
        lease_expires_at=lease_expires_at,
        cancel_requested=False,
    )


@router.post("/runtime/runs/{run_id}/complete", response_model=AgentRunRead)
async def complete_agent_run(
    run_id: UUID,
    payload: WorkerCompleteRequest,
    principal: WorkerPrincipal = Depends(get_worker_principal),
    session: AsyncSession = Depends(get_session),
) -> AgentRun:
    run = await _get_owned_lease(session, principal, run_id, payload)
    if run.status != "running":
        raise HTTPException(status_code=409, detail="Only a running run can complete.")
    now = datetime.now(UTC)
    if run.cancel_requested_at is not None:
        run.status = "cancelled"
        run.completed_at = now
        _clear_lease(run)
        await settle_run_tokens(session, run_id=run.id, attempt_count=run.attempt_count)
        await record_run_event(
            session, run, event_type="agent_run.cancelled_before_completion",
            worker_credential_id=principal.credential_id,
            worker_instance_id=payload.worker_instance_id,
        )
    else:
        valid, reason = await _validate_run_authority(session, run, now=now)
        if not valid:
            run.status = "cancelled"
            run.completed_at = now
            run.last_error_code = reason
            _clear_lease(run)
            await settle_run_tokens(session, run_id=run.id, attempt_count=run.attempt_count)
            await record_run_event(
                session, run, event_type="agent_run.completion_denied",
                worker_credential_id=principal.credential_id,
                worker_instance_id=payload.worker_instance_id,
                metadata={"reason": reason or "unknown"},
            )
        else:
            try:
                output_json = canonical_json(payload.output_payload)
            except (TypeError, ValueError):
                raise HTTPException(status_code=422, detail="Run output must be strict JSON.") from None
            if len(output_json.encode("utf-8")) > 32768:
                raise HTTPException(status_code=413, detail="Run output exceeds the 32 KiB limit.")
            usage = payload.output_payload.get("usage")
            provider_name = payload.output_payload.get("provider")
            model_name = payload.output_payload.get("model")
            latency_ms = payload.output_payload.get("latency_ms")
            if (
                not isinstance(usage, dict)
                or not isinstance(provider_name, str)
                or not provider_name
                or not isinstance(model_name, str)
                or not model_name
                or not isinstance(usage.get("prompt_tokens"), int)
                or isinstance(usage.get("prompt_tokens"), bool)
                or not isinstance(usage.get("completion_tokens"), int)
                or isinstance(usage.get("completion_tokens"), bool)
                or not isinstance(latency_ms, int)
                or isinstance(latency_ms, bool)
                or usage["prompt_tokens"] < 0
                or usage["completion_tokens"] < 0
                or latency_ms < 0
                or usage["prompt_tokens"] > 10000000
                or usage["completion_tokens"] > 10000000
                or latency_ms > 3600000
            ):
                raise HTTPException(
                    status_code=422,
                    detail="A completed advisory run must include valid provider usage metadata.",
                )
            session.add(
                ModelUsageEvent(
                    organisation_id=run.organisation_id,
                    workspace_id=run.workspace_id,
                    run_id=run.id,
                    agent_id=run.agent_id,
                    provider=provider_name[:80],
                    model=model_name[:160],
                    prompt_tokens=usage["prompt_tokens"],
                    completion_tokens=usage["completion_tokens"],
                    latency_ms=latency_ms,
                    source="worker_reported",
                )
            )
            await settle_run_tokens(
                session,
                run_id=run.id,
                attempt_count=run.attempt_count,
                actual_tokens=usage["prompt_tokens"] + usage["completion_tokens"],
            )
            run.status = "succeeded"
            run.output_payload = payload.output_payload
            run.completed_at = now
            _clear_lease(run)
            await record_run_event(
                session, run, event_type="agent_run.succeeded",
                worker_credential_id=principal.credential_id,
                worker_instance_id=payload.worker_instance_id,
                metadata={"output_hash": digest_json(payload.output_payload)},
            )
    await session.flush()
    await session.refresh(run)
    await session.commit()
    return run


@router.post("/runtime/runs/{run_id}/fail", response_model=AgentRunRead)
async def fail_agent_run(
    run_id: UUID,
    payload: WorkerFailRequest,
    principal: WorkerPrincipal = Depends(get_worker_principal),
    session: AsyncSession = Depends(get_session),
) -> AgentRun:
    run = await _get_owned_lease(session, principal, run_id, payload)
    now = datetime.now(UTC)
    valid, reason = await _validate_run_authority(session, run, now=now)
    _clear_lease(run)
    if run.cancel_requested_at is not None or not valid:
        run.status = "cancelled"
        run.completed_at = now
        run.last_error_code = "cancelled" if run.cancel_requested_at is not None else reason
        await settle_run_tokens(session, run_id=run.id, attempt_count=run.attempt_count)
        event_type = "agent_run.cancelled_after_failure"
    elif payload.retryable and run.attempt_count < run.max_attempts and run.hard_deadline_at > now:
        delay_seconds = min(300, 5 * (2 ** max(0, run.attempt_count - 1)))
        run.status = "queued"
        run.next_attempt_at = now + timedelta(seconds=delay_seconds)
        run.last_error_code = payload.error_code
        run.last_error_message = _sanitize_error_message(payload.message)
        event_type = "agent_run.retry_scheduled"
    else:
        run.status = "failed"
        run.completed_at = now
        run.last_error_code = payload.error_code
        run.last_error_message = _sanitize_error_message(payload.message)
        await settle_run_tokens(session, run_id=run.id, attempt_count=run.attempt_count)
        event_type = "agent_run.failed"
    await record_run_event(
        session,
        run,
        event_type=event_type,
        worker_credential_id=principal.credential_id,
        worker_instance_id=payload.worker_instance_id,
        metadata={
            "error_code": payload.error_code,
            "retryable": payload.retryable,
            "retry_scheduled": run.status == "queued",
        },
    )
    await session.flush()
    await session.refresh(run)
    await session.commit()
    return run


@router.get("/runtime/budget", response_model=WorkspaceTokenBudgetRead)
async def read_workspace_token_budget(
    context: RequestContext = Depends(require_permission("agent.run.read")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    result = await get_workspace_budget(session, context.organisation_id, context.workspace_id)
    await session.commit()
    return result


@router.put("/runtime/budget", response_model=WorkspaceTokenBudgetRead)
async def write_workspace_token_budget(
    payload: WorkspaceTokenBudgetUpdate,
    context: RequestContext = Depends(require_permission("agent.run.worker_manage")),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    try:
        result = await update_workspace_budget(
            session, context.organisation_id, context.workspace_id,
            enabled=payload.enabled, monthly_limit_tokens=payload.monthly_limit_tokens,
        )
    except ValueError as error:
        await session.rollback()
        raise HTTPException(status_code=409, detail=str(error)) from None
    await session.commit()
    return result
