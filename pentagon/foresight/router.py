import hashlib
import hmac
import secrets
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.core.database import get_session
from pentagon.core.request_context import RequestContext
from pentagon.foresight.models import (
    SimulationResult,
    SimulationRun,
    SimulationRunEvent,
    SimulationScenario,
    SimulationScenarioVersion,
)
from pentagon.foresight.schemas import (
    ScenarioCreate,
    ScenarioRead,
    ScenarioVersionCreate,
    ScenarioVersionRead,
    SimulationReconcileRequest,
    SimulationResultRead,
    SimulationRunCreate,
    SimulationRunEventRead,
    SimulationRunRead,
    SimulationWorkerClaimedRun,
    SimulationWorkerClaimRequest,
    SimulationWorkerClaimResponse,
    SimulationWorkerComplete,
    SimulationWorkerCredentialCreate,
    SimulationWorkerCredentialCreated,
    SimulationWorkerCredentialRead,
    SimulationWorkerCredentialUpdate,
    SimulationWorkerFail,
    SimulationWorkerHeartbeatResponse,
    SimulationWorkerLease,
)
from pentagon.foresight.service import (
    append_simulation_event,
    digest_json,
    simulation_approval_payload,
    validate_result_for_run,
)
from pentagon.governance.approval_models import ApprovalRequest, PolicyRule
from pentagon.governance.service import record_event
from pentagon.identity.dependencies import require_permission
from pentagon.runtime.models import WorkerCredential
from pentagon.runtime.router import get_worker_principal
from pentagon.runtime.schemas import WorkerPrincipal

router = APIRouter(prefix="/foresight", tags=["simulation and foresight"])
SIMULATION_POLICY_KEY = "foresight.simulation.run"

def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _clear_lease(run: SimulationRun) -> None:
    run.worker_credential_id = None
    run.worker_instance_id = None
    run.lease_token_hash = None
    run.lease_expires_at = None
    run.heartbeat_at = None


async def _append_event(
    session: AsyncSession,
    run: SimulationRun,
    event_type: str,
    payload: dict[str, object] | None = None,
) -> None:
    await append_simulation_event(
        session,
        run,
        event_type=event_type,
        payload=payload,
    )


async def _validate_approved_run(
    session: AsyncSession,
    run: SimulationRun,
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
        return False, "approval_expired"
    policy = await session.scalar(
        select(PolicyRule).where(
            PolicyRule.id == approval.policy_rule_id,
            PolicyRule.organisation_id == run.organisation_id,
            PolicyRule.workspace_id == run.workspace_id,
        )
    )
    if (
        approval.status != "approved"
        or approval.action_key != SIMULATION_POLICY_KEY
        or approval.resource_type != "simulation_run"
        or approval.resource_id != run.id
        or policy is None
        or not policy.enabled
        or policy.effect != "require_approval"
    ):
        return False, "approval_or_policy_inactive"

    expected = simulation_approval_payload(run)
    if approval.action_payload != expected or digest_json(expected) != approval.payload_hash:
        return False, "approval_payload_integrity_failed"
    return True, None


async def _owned_lease(
    session: AsyncSession,
    principal: WorkerPrincipal,
    run_id: UUID,
    payload: SimulationWorkerLease,
) -> SimulationRun:
    if principal.worker_kind != "simulation":
        raise HTTPException(status_code=403, detail="A simulation worker credential is required.")
    run = await session.scalar(
        select(SimulationRun)
        .where(
            SimulationRun.id == run_id,
            SimulationRun.organisation_id == principal.organisation_id,
            SimulationRun.workspace_id == principal.workspace_id,
        )
        .with_for_update()
    )
    if run is None:
        raise HTTPException(status_code=404, detail="Simulation run not found.")
    if (
        run.worker_credential_id != principal.credential_id
        or run.worker_instance_id != payload.worker_instance_id
        or run.lease_token_hash is None
        or not hmac.compare_digest(
            run.lease_token_hash,
            _token_hash(payload.lease_token),
        )
        or run.lease_generation != payload.lease_generation
    ):
        raise HTTPException(status_code=409, detail="Simulation worker lease is not owned by this attempt.")
    now = datetime.now(UTC)
    if run.lease_expires_at is None or run.lease_expires_at <= now:
        raise HTTPException(status_code=409, detail="Simulation worker lease has expired.")
    if run.status not in {"claimed", "running", "cancelling"}:
        raise HTTPException(status_code=409, detail=f"Simulation run is already {run.status}.")
    return run


@router.post(
    "/workers",
    response_model=SimulationWorkerCredentialCreated,
    status_code=status.HTTP_201_CREATED,
)
async def create_simulation_worker_credential(
    payload: SimulationWorkerCredentialCreate,
    context: RequestContext = Depends(require_permission("foresight.worker.manage")),
    session: AsyncSession = Depends(get_session),
) -> SimulationWorkerCredentialCreated:
    name = payload.name.strip()
    token = "ptw_" + secrets.token_urlsafe(36)
    credential = WorkerCredential(
        organisation_id=context.organisation_id,
        workspace_id=context.workspace_id,
        created_by=context.user_id,
        name=name,
        token_hash=_token_hash(token),
        worker_kind="simulation",
        is_active=True,
    )
    session.add(credential)
    await session.flush()
    await record_event(
        session,
        context,
        event_type="simulation_worker_credential.created",
        resource_type="worker_credential",
        resource_id=credential.id,
        metadata={"name": name, "worker_kind": "simulation"},
    )
    response = SimulationWorkerCredentialCreated(
        id=credential.id,
        name=credential.name,
        worker_kind="simulation",
        is_active=credential.is_active,
        created_at=credential.created_at,
        token=token,
    )
    await session.commit()
    return response


@router.get(
    "/workers",
    response_model=list[SimulationWorkerCredentialRead],
)
async def list_simulation_worker_credentials(
    context: RequestContext = Depends(require_permission("foresight.worker.manage")),
    session: AsyncSession = Depends(get_session),
) -> list[SimulationWorkerCredentialRead]:
    credentials = list(
        (
            await session.scalars(
                select(WorkerCredential)
                .where(
                    WorkerCredential.organisation_id == context.organisation_id,
                    WorkerCredential.workspace_id == context.workspace_id,
                    WorkerCredential.worker_kind == "simulation",
                )
                .order_by(WorkerCredential.created_at.desc())
            )
        ).all()
    )
    return [
        SimulationWorkerCredentialRead(
            id=item.id,
            name=item.name,
            worker_kind="simulation",
            is_active=item.is_active,
            last_used_at=item.last_used_at,
            created_at=item.created_at,
        )
        for item in credentials
    ]


@router.patch(
    "/workers/{credential_id}",
    response_model=SimulationWorkerCredentialRead,
)
async def update_simulation_worker_credential(
    credential_id: UUID,
    payload: SimulationWorkerCredentialUpdate,
    context: RequestContext = Depends(require_permission("foresight.worker.manage")),
    session: AsyncSession = Depends(get_session),
) -> SimulationWorkerCredentialRead:
    credential = await session.scalar(
        select(WorkerCredential)
        .where(
            WorkerCredential.id == credential_id,
            WorkerCredential.organisation_id == context.organisation_id,
            WorkerCredential.workspace_id == context.workspace_id,
            WorkerCredential.worker_kind == "simulation",
        )
        .with_for_update()
    )
    if credential is None:
        raise HTTPException(status_code=404, detail="Simulation worker credential not found.")
    credential.is_active = payload.is_active
    await record_event(
        session,
        context,
        event_type=(
            "simulation_worker_credential.activated"
            if payload.is_active
            else "simulation_worker_credential.revoked"
        ),
        resource_type="worker_credential",
        resource_id=credential.id,
        metadata={"worker_kind": "simulation", "is_active": payload.is_active},
    )
    await session.flush()
    await session.refresh(credential)
    response = SimulationWorkerCredentialRead(
        id=credential.id,
        name=credential.name,
        worker_kind="simulation",
        is_active=credential.is_active,
        last_used_at=credential.last_used_at,
        created_at=credential.created_at,
    )
    await session.commit()
    return response


@router.post(
    "/scenarios",
    response_model=ScenarioRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_scenario(
    payload: ScenarioCreate,
    context: RequestContext = Depends(require_permission("foresight.scenario.manage")),
    session: AsyncSession = Depends(get_session),
) -> SimulationScenario:
    existing = await session.scalar(
        select(SimulationScenario.id).where(
            SimulationScenario.organisation_id == context.organisation_id,
            SimulationScenario.workspace_id == context.workspace_id,
            SimulationScenario.scenario_key == payload.scenario_key,
        )
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="A scenario with this key already exists.")
    scenario = SimulationScenario(
        organisation_id=context.organisation_id,
        workspace_id=context.workspace_id,
        created_by=context.user_id,
        scenario_key=payload.scenario_key,
        title=payload.title.strip(),
        description=payload.description.strip(),
        status="draft",
    )
    session.add(scenario)
    await session.flush()
    await record_event(
        session,
        context,
        event_type="simulation_scenario.created",
        resource_type="simulation_scenario",
        resource_id=scenario.id,
        metadata={"scenario_key": scenario.scenario_key},
    )
    await session.refresh(scenario)
    await session.commit()
    return scenario


@router.get("/scenarios", response_model=list[ScenarioRead])
async def list_scenarios(
    context: RequestContext = Depends(require_permission("foresight.run.read")),
    session: AsyncSession = Depends(get_session),
) -> list[SimulationScenario]:
    statement = (
        select(SimulationScenario)
        .where(
            SimulationScenario.organisation_id == context.organisation_id,
            SimulationScenario.workspace_id == context.workspace_id,
        )
        .order_by(SimulationScenario.created_at.desc())
    )
    return list((await session.scalars(statement)).all())


@router.post(
    "/scenarios/{scenario_id}/versions",
    response_model=ScenarioVersionRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_scenario_version(
    scenario_id: UUID,
    payload: ScenarioVersionCreate,
    context: RequestContext = Depends(require_permission("foresight.scenario.manage")),
    session: AsyncSession = Depends(get_session),
) -> SimulationScenarioVersion:
    scenario = await session.scalar(
        select(SimulationScenario)
        .where(
            SimulationScenario.id == scenario_id,
            SimulationScenario.organisation_id == context.organisation_id,
            SimulationScenario.workspace_id == context.workspace_id,
        )
        .with_for_update()
    )
    if scenario is None:
        raise HTTPException(status_code=404, detail="Simulation scenario not found.")
    if scenario.status == "archived":
        raise HTTPException(status_code=409, detail="An archived scenario cannot receive a new version.")
    latest = await session.scalar(
        select(func.max(SimulationScenarioVersion.version)).where(
            SimulationScenarioVersion.scenario_id == scenario.id,
            SimulationScenarioVersion.organisation_id == context.organisation_id,
            SimulationScenarioVersion.workspace_id == context.workspace_id,
        )
    )
    specification = dict(payload.specification)
    version = SimulationScenarioVersion(
        organisation_id=context.organisation_id,
        workspace_id=context.workspace_id,
        scenario_id=scenario.id,
        created_by=context.user_id,
        version=int(latest or 0) + 1,
        scenario_type=payload.scenario_type,
        specification=specification,
        specification_hash=digest_json(specification),
        is_published=True,
    )
    session.add(version)
    scenario.status = "published"
    await session.flush()
    await record_event(
        session,
        context,
        event_type="simulation_scenario.version_published",
        resource_type="simulation_scenario_version",
        resource_id=version.id,
        metadata={
            "scenario_id": str(scenario.id),
            "version": version.version,
            "scenario_type": version.scenario_type,
            "specification_hash": version.specification_hash,
        },
    )
    await session.refresh(version)
    await session.commit()
    return version


@router.get(
    "/scenarios/{scenario_id}/versions",
    response_model=list[ScenarioVersionRead],
)
async def list_scenario_versions(
    scenario_id: UUID,
    context: RequestContext = Depends(require_permission("foresight.run.read")),
    session: AsyncSession = Depends(get_session),
) -> list[SimulationScenarioVersion]:
    scenario = await session.scalar(
        select(SimulationScenario.id).where(
            SimulationScenario.id == scenario_id,
            SimulationScenario.organisation_id == context.organisation_id,
            SimulationScenario.workspace_id == context.workspace_id,
        )
    )
    if scenario is None:
        raise HTTPException(status_code=404, detail="Simulation scenario not found.")
    statement = (
        select(SimulationScenarioVersion)
        .where(
            SimulationScenarioVersion.scenario_id == scenario_id,
            SimulationScenarioVersion.organisation_id == context.organisation_id,
            SimulationScenarioVersion.workspace_id == context.workspace_id,
        )
        .order_by(SimulationScenarioVersion.version.desc())
    )
    return list((await session.scalars(statement)).all())


@router.post("/runs", response_model=SimulationRunRead, status_code=status.HTTP_201_CREATED)
async def create_simulation_run(
    payload: SimulationRunCreate,
    context: RequestContext = Depends(require_permission("foresight.run.request")),
    session: AsyncSession = Depends(get_session),
) -> SimulationRun:
    version = await session.scalar(
        select(SimulationScenarioVersion).where(
            SimulationScenarioVersion.id == payload.scenario_version_id,
            SimulationScenarioVersion.organisation_id == context.organisation_id,
            SimulationScenarioVersion.workspace_id == context.workspace_id,
            SimulationScenarioVersion.is_published.is_(True),
        )
    )
    if version is None:
        raise HTTPException(status_code=404, detail="Published scenario version not found.")
    scenario = await session.scalar(
        select(SimulationScenario).where(
            SimulationScenario.id == version.scenario_id,
            SimulationScenario.organisation_id == context.organisation_id,
            SimulationScenario.workspace_id == context.workspace_id,
            SimulationScenario.status == "published",
        )
    )
    if scenario is None:
        raise HTTPException(status_code=409, detail="The scenario is not published.")
    request_manifest = {
        "scenario_id": str(scenario.id),
        "scenario_key": scenario.scenario_key,
        "scenario_version_id": str(version.id),
        "scenario_version": version.version,
        "scenario_type": version.scenario_type,
        "scenario_specification_hash": version.specification_hash,
        "engine": {"name": "Mesa", "version": "3.5.4"},
        "seed": payload.seed,
        "steps": payload.steps,
        "configuration": version.specification,
        "limits": {
            "max_steps": 1000,
            "cpu_count": 1,
            "memory_mb": 512,
            "network_access": "internal-control-plane-only",
            "external_data": False,
            "llm_inference": False,
        },
        "data_type": "synthetic",
    }
    request_hash = digest_json(request_manifest)
    existing = await session.scalar(
        select(SimulationRun).where(
            SimulationRun.organisation_id == context.organisation_id,
            SimulationRun.workspace_id == context.workspace_id,
            SimulationRun.idempotency_key == payload.idempotency_key,
        )
    )
    if existing is not None:
        if existing.request_hash != request_hash:
            raise HTTPException(
                status_code=409,
                detail="Idempotency key was already used for a different simulation request.",
            )
        return existing

    policy = await session.scalar(
        select(PolicyRule).where(
            PolicyRule.organisation_id == context.organisation_id,
            PolicyRule.workspace_id == context.workspace_id,
            PolicyRule.action_key == SIMULATION_POLICY_KEY,
            PolicyRule.enabled.is_(True),
        )
    )
    if policy is None:
        raise HTTPException(
            status_code=403,
            detail="No enabled foresight.simulation.run policy exists; simulation is denied.",
        )
    if policy.effect != "require_approval":
        await record_event(
            session,
            context,
            event_type="policy.action.denied",
            resource_type="policy_rule",
            resource_id=policy.id,
            metadata={
                "action_key": SIMULATION_POLICY_KEY,
                "reason": "simulation_requires_approval_policy",
                "configured_effect": policy.effect,
            },
        )
        await session.commit()
        raise HTTPException(
            status_code=403,
            detail="Simulation runs require an enabled require_approval policy.",
        )

    now = datetime.now(UTC)
    run = SimulationRun(
        organisation_id=context.organisation_id,
        workspace_id=context.workspace_id,
        scenario_id=scenario.id,
        scenario_version_id=version.id,
        requested_by=context.user_id,
        approval_request_id=None,
        idempotency_key=payload.idempotency_key,
        request_hash=request_hash,
        scenario_type=version.scenario_type,
        seed=payload.seed,
        steps=payload.steps,
        manifest=request_manifest,
        manifest_hash=digest_json(request_manifest),
        status="awaiting_approval",
        attempt_count=0,
        max_attempts=2,
        hard_deadline_at=now + timedelta(minutes=15),
    )
    session.add(run)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=409,
            detail="A concurrent request used this simulation idempotency key. Retry with the same key.",
        ) from None
    approval_payload = simulation_approval_payload(run)
    approval = ApprovalRequest(
        organisation_id=context.organisation_id,
        workspace_id=context.workspace_id,
        policy_rule_id=policy.id,
        requested_by=context.user_id,
        action_key=SIMULATION_POLICY_KEY,
        resource_type="simulation_run",
        resource_id=run.id,
        title=f"Run simulation: {scenario.title}",
        reason="Authorise a bounded deterministic Mesa simulation using the published version.",
        action_payload=approval_payload,
        payload_hash=digest_json(approval_payload),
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
    await _append_event(
        session,
        run,
        "simulation_run.requested",
        {
            "approval_request_id": str(approval.id),
            "manifest_hash": run.manifest_hash,
            "scenario_version_id": str(version.id),
        },
    )
    await record_event(
        session,
        context,
        event_type="simulation_run.requested",
        resource_type="simulation_run",
        resource_id=run.id,
        metadata={
            "scenario_id": str(scenario.id),
            "scenario_version_id": str(version.id),
            "manifest_hash": run.manifest_hash,
            "approval_request_id": str(approval.id),
        },
    )
    await session.flush()
    await session.refresh(run)
    await session.commit()
    return run


@router.get("/runs", response_model=list[SimulationRunRead])
async def list_simulation_runs(
    run_status: str | None = Query(default=None, alias="status", max_length=32),
    limit: int = Query(default=50, ge=1, le=200),
    context: RequestContext = Depends(require_permission("foresight.run.read")),
    session: AsyncSession = Depends(get_session),
) -> list[SimulationRun]:
    statement = (
        select(SimulationRun)
        .where(
            SimulationRun.organisation_id == context.organisation_id,
            SimulationRun.workspace_id == context.workspace_id,
        )
        .order_by(SimulationRun.created_at.desc())
        .limit(limit)
    )
    if run_status:
        statement = statement.where(SimulationRun.status == run_status)
    return list((await session.scalars(statement)).all())


@router.get("/runs/{run_id}", response_model=SimulationRunRead)
async def get_simulation_run(
    run_id: UUID,
    context: RequestContext = Depends(require_permission("foresight.run.read")),
    session: AsyncSession = Depends(get_session),
) -> SimulationRun:
    run = await session.scalar(
        select(SimulationRun).where(
            SimulationRun.id == run_id,
            SimulationRun.organisation_id == context.organisation_id,
            SimulationRun.workspace_id == context.workspace_id,
        )
    )
    if run is None:
        raise HTTPException(status_code=404, detail="Simulation run not found.")
    return run


@router.get(
    "/runs/{run_id}/events",
    response_model=list[SimulationRunEventRead],
)
async def list_simulation_events(
    run_id: UUID,
    after_sequence: int = Query(default=0, ge=0),
    limit: int = Query(default=100, ge=1, le=500),
    context: RequestContext = Depends(require_permission("foresight.run.read")),
    session: AsyncSession = Depends(get_session),
) -> list[SimulationRunEvent]:
    run = await session.scalar(
        select(SimulationRun.id).where(
            SimulationRun.id == run_id,
            SimulationRun.organisation_id == context.organisation_id,
            SimulationRun.workspace_id == context.workspace_id,
        )
    )
    if run is None:
        raise HTTPException(status_code=404, detail="Simulation run not found.")
    statement = (
        select(SimulationRunEvent)
        .where(
            SimulationRunEvent.run_id == run_id,
            SimulationRunEvent.organisation_id == context.organisation_id,
            SimulationRunEvent.workspace_id == context.workspace_id,
            SimulationRunEvent.sequence > after_sequence,
        )
        .order_by(SimulationRunEvent.sequence)
        .limit(limit)
    )
    return list((await session.scalars(statement)).all())


@router.get(
    "/runs/{run_id}/results",
    response_model=SimulationResultRead,
)
async def get_simulation_result(
    run_id: UUID,
    context: RequestContext = Depends(require_permission("foresight.run.read")),
    session: AsyncSession = Depends(get_session),
) -> SimulationResult:
    result = await session.scalar(
        select(SimulationResult).where(
            SimulationResult.run_id == run_id,
            SimulationResult.organisation_id == context.organisation_id,
            SimulationResult.workspace_id == context.workspace_id,
        )
    )
    if result is None:
        raise HTTPException(status_code=404, detail="Accepted simulation result not found.")
    return result


@router.post("/runs/{run_id}/cancel", response_model=SimulationRunRead)
async def cancel_simulation_run(
    run_id: UUID,
    context: RequestContext = Depends(require_permission("foresight.run.cancel")),
    session: AsyncSession = Depends(get_session),
) -> SimulationRun:
    run = await session.scalar(
        select(SimulationRun)
        .where(
            SimulationRun.id == run_id,
            SimulationRun.organisation_id == context.organisation_id,
            SimulationRun.workspace_id == context.workspace_id,
        )
        .with_for_update()
    )
    if run is None:
        raise HTTPException(status_code=404, detail="Simulation run not found.")
    roles = {context.organisation_role, context.workspace_role}
    if run.requested_by != context.user_id and not roles.intersection({"owner", "admin"}):
        raise HTTPException(status_code=403, detail="Only the requester or an owner/admin can cancel this run.")
    if run.status in {"completed", "failed", "cancelled"}:
        raise HTTPException(status_code=409, detail=f"Simulation run is already {run.status}.")
    if run.status == "reconciliation_required":
        raise HTTPException(
            status_code=409,
            detail="This run must be resolved through evidence-backed reconciliation.",
        )
    if run.status == "cancelling":
        return run
    now = datetime.now(UTC)
    if run.status in {"awaiting_approval", "queued"}:
        run.status = "cancelled"
        run.completed_at = now
        if run.approval_request_id is not None:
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
                approval.resolved_at = now
        event_type = "simulation_run.cancelled"
    else:
        run.cancel_requested_at = run.cancel_requested_at or now
        run.status = "cancelling"
        event_type = "simulation_run.cancellation_requested"
    await _append_event(session, run, event_type, {"actor_user_id": str(context.user_id)})
    await record_event(
        session,
        context,
        event_type=event_type,
        resource_type="simulation_run",
        resource_id=run.id,
        metadata={"status": run.status},
    )
    await session.flush()
    await session.refresh(run)
    await session.commit()
    return run


@router.post("/runs/{run_id}/reconcile", response_model=SimulationRunRead)
async def reconcile_simulation_run(
    run_id: UUID,
    payload: SimulationReconcileRequest,
    context: RequestContext = Depends(require_permission("foresight.run.reconcile")),
    session: AsyncSession = Depends(get_session),
) -> SimulationRun:
    run = await session.scalar(
        select(SimulationRun)
        .where(
            SimulationRun.id == run_id,
            SimulationRun.organisation_id == context.organisation_id,
            SimulationRun.workspace_id == context.workspace_id,
        )
        .with_for_update()
    )
    if run is None:
        raise HTTPException(status_code=404, detail="Simulation run not found.")
    if run.status != "reconciliation_required":
        raise HTTPException(status_code=409, detail="Only a run requiring reconciliation can be resolved.")
    if not payload.provider_stopped_confirmed:
        raise HTTPException(
            status_code=409,
            detail="The previous simulation process must be confirmed stopped before resolution.",
        )
    now = datetime.now(UTC)
    if payload.resolution == "retry":
        if run.attempt_count >= run.max_attempts or run.hard_deadline_at <= now:
            raise HTTPException(status_code=409, detail="The simulation retry budget or deadline is exhausted.")
        run.status = "queued"
    elif payload.resolution == "failed":
        run.status = "failed"
        run.completed_at = now
    else:
        run.status = "cancelled"
        run.completed_at = now
    _clear_lease(run)
    run.last_error_code = None if payload.resolution == "retry" else "operator_reconciled"
    run.last_error_message = None if payload.resolution == "retry" else payload.reason[:1000]
    await _append_event(
        session,
        run,
        "simulation_run.reconciled",
        {
            "resolution": payload.resolution,
            "provider_stopped_confirmed": True,
            "evidence_reference": payload.evidence_reference,
            "reason": payload.reason,
            "actor_user_id": str(context.user_id),
        },
    )
    await record_event(
        session,
        context,
        event_type="simulation_run.reconciled",
        resource_type="simulation_run",
        resource_id=run.id,
        metadata={
            "resolution": payload.resolution,
            "evidence_reference": payload.evidence_reference,
        },
    )
    await session.flush()
    await session.refresh(run)
    await session.commit()
    return run


@router.post("/worker/claim", response_model=SimulationWorkerClaimResponse)
async def claim_simulation_run(
    payload: SimulationWorkerClaimRequest,
    principal: WorkerPrincipal = Depends(get_worker_principal),
    session: AsyncSession = Depends(get_session),
) -> SimulationWorkerClaimResponse:
    if principal.worker_kind != "simulation":
        raise HTTPException(status_code=403, detail="A simulation worker credential is required.")
    now = datetime.now(UTC)
    stale_runs = list(
        (
            await session.scalars(
                select(SimulationRun)
                .where(
                    SimulationRun.organisation_id == principal.organisation_id,
                    SimulationRun.workspace_id == principal.workspace_id,
                    SimulationRun.status.in_({"claimed", "running", "cancelling"}),
                    SimulationRun.lease_expires_at <= now,
                )
                .order_by(SimulationRun.lease_expires_at)
                .limit(20)
                .with_for_update(skip_locked=True)
            )
        ).all()
    )
    for stale in stale_runs:
        stale.status = "reconciliation_required"
        await _append_event(
            session,
            stale,
            "simulation_run.lease_expired_reconciliation_required",
            {
                "lease_generation": stale.lease_generation,
                "worker_instance_id": stale.worker_instance_id or "",
            },
        )

    run = await session.scalar(
        select(SimulationRun)
        .where(
            SimulationRun.organisation_id == principal.organisation_id,
            SimulationRun.workspace_id == principal.workspace_id,
            SimulationRun.status == "queued",
            SimulationRun.hard_deadline_at > now,
            SimulationRun.attempt_count < SimulationRun.max_attempts,
        )
        .order_by(SimulationRun.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if run is None:
        await session.commit()
        return SimulationWorkerClaimResponse(run=None)
    valid, reason = await _validate_approved_run(session, run, now=now)
    if not valid:
        run.status = "cancelled"
        run.completed_at = now
        run.last_error_code = reason
        await _append_event(
            session,
            run,
            "simulation_run.claim_denied",
            {"reason": reason or "unknown"},
        )
        await session.commit()
        return SimulationWorkerClaimResponse(run=None)

    lease_token = secrets.token_urlsafe(40)
    run.lease_generation += 1
    run.attempt_count += 1
    run.status = "claimed"
    run.worker_credential_id = principal.credential_id
    run.worker_instance_id = payload.worker_instance_id
    run.lease_token_hash = _token_hash(lease_token)
    run.lease_expires_at = min(
        now + timedelta(seconds=payload.lease_seconds),
        run.hard_deadline_at,
    )
    run.heartbeat_at = now
    await _append_event(
        session,
        run,
        "simulation_run.claimed",
        {
            "attempt": run.attempt_count,
            "lease_generation": run.lease_generation,
            "worker_instance_id": payload.worker_instance_id,
        },
    )
    response = SimulationWorkerClaimedRun(
        id=run.id,
        scenario_type=run.scenario_type,
        seed=run.seed,
        steps=run.steps,
        manifest=run.manifest,
        manifest_hash=run.manifest_hash,
        attempt=run.attempt_count,
        lease_generation=run.lease_generation,
        lease_token=lease_token,
        lease_expires_at=run.lease_expires_at,
        hard_deadline_at=run.hard_deadline_at,
    )
    await session.commit()
    return SimulationWorkerClaimResponse(run=response)


@router.post("/worker/runs/{run_id}/start")
async def start_simulation_run(
    run_id: UUID,
    payload: SimulationWorkerLease,
    principal: WorkerPrincipal = Depends(get_worker_principal),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    run = await _owned_lease(session, principal, run_id, payload)
    if run.status != "claimed":
        raise HTTPException(status_code=409, detail="Only a claimed simulation run can start.")
    valid, reason = await _validate_approved_run(session, run, now=datetime.now(UTC))
    if not valid:
        run.status = "cancelling"
        run.cancel_requested_at = datetime.now(UTC)
        await _append_event(
            session,
            run,
            "simulation_run.start_denied",
            {"reason": reason or "unknown"},
        )
        await session.commit()
        raise HTTPException(status_code=409, detail="The simulation run is no longer authorised.")
    run.status = "running"
    run.started_at = datetime.now(UTC)
    run.heartbeat_at = run.started_at
    await _append_event(session, run, "simulation_run.started")
    await session.commit()
    return {"run_id": str(run.id), "status": run.status, "lease_generation": run.lease_generation}


@router.post(
    "/worker/runs/{run_id}/heartbeat",
    response_model=SimulationWorkerHeartbeatResponse,
)
async def heartbeat_simulation_run(
    run_id: UUID,
    payload: SimulationWorkerLease,
    principal: WorkerPrincipal = Depends(get_worker_principal),
    session: AsyncSession = Depends(get_session),
) -> SimulationWorkerHeartbeatResponse:
    run = await _owned_lease(session, principal, run_id, payload)
    now = datetime.now(UTC)
    valid, reason = await _validate_approved_run(session, run, now=now)
    cancel_requested = run.cancel_requested_at is not None or not valid
    if cancel_requested:
        if run.status != "cancelling":
            run.status = "cancelling"
            run.cancel_requested_at = run.cancel_requested_at or now
            await _append_event(
                session,
                run,
                "simulation_run.cancellation_required",
                {"reason": reason or "user_requested"},
            )
        await session.commit()
        return SimulationWorkerHeartbeatResponse(
            run_id=run.id,
            lease_generation=run.lease_generation,
            lease_expires_at=run.lease_expires_at or now,
            cancel_requested=True,
        )

    lease_expires_at = min(now + timedelta(seconds=60), run.hard_deadline_at)
    run.lease_expires_at = lease_expires_at
    run.heartbeat_at = now
    await session.commit()
    return SimulationWorkerHeartbeatResponse(
        run_id=run.id,
        lease_generation=run.lease_generation,
        lease_expires_at=lease_expires_at,
        cancel_requested=False,
    )


@router.post("/worker/runs/{run_id}/complete")
async def complete_simulation_run(
    run_id: UUID,
    payload: SimulationWorkerComplete,
    principal: WorkerPrincipal = Depends(get_worker_principal),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    run = await _owned_lease(session, principal, run_id, payload)
    if run.status != "running":
        raise HTTPException(status_code=409, detail="Only a running simulation can complete.")
    if run.cancel_requested_at is not None:
        raise HTTPException(status_code=409, detail="Cancellation must be acknowledged before completion.")
    valid, reason = await _validate_approved_run(session, run, now=datetime.now(UTC))
    if not valid:
        run.status = "cancelling"
        run.cancel_requested_at = datetime.now(UTC)
        await _append_event(
            session,
            run,
            "simulation_run.completion_denied",
            {"reason": reason or "unknown"},
        )
        await session.commit()
        raise HTTPException(status_code=409, detail="The simulation run is no longer authorised.")
    try:
        result_hash = validate_result_for_run(run, payload.result_payload)
    except ValueError as error:
        raise HTTPException(status_code=422, detail=str(error)) from None
    result = SimulationResult(
        organisation_id=run.organisation_id,
        workspace_id=run.workspace_id,
        run_id=run.id,
        accepted_attempt_generation=run.lease_generation,
        manifest_hash=run.manifest_hash,
        result_hash=result_hash,
        result_payload=payload.result_payload,
    )
    session.add(result)
    run.status = "completed"
    run.completed_at = datetime.now(UTC)
    _clear_lease(run)
    await _append_event(
        session,
        run,
        "simulation_run.completed",
        {
            "result_hash": result_hash,
            "manifest_hash": run.manifest_hash,
            "accepted_attempt_generation": run.lease_generation,
        },
    )
    await session.flush()
    await session.commit()
    return {
        "run_id": str(run.id),
        "status": "completed",
        "result_hash": result_hash,
    }


@router.post("/worker/runs/{run_id}/fail")
async def fail_simulation_run(
    run_id: UUID,
    payload: SimulationWorkerFail,
    principal: WorkerPrincipal = Depends(get_worker_principal),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    run = await _owned_lease(session, principal, run_id, payload)
    now = datetime.now(UTC)
    if run.cancel_requested_at is not None or run.status == "cancelling":
        run.status = "cancelled"
        run.completed_at = now
        event_type = "simulation_run.cancelled_after_failure"
    elif (
        payload.retryable
        and run.attempt_count < run.max_attempts
        and run.hard_deadline_at > now
    ):
        run.status = "queued"
        run.last_error_code = payload.error_code
        run.last_error_message = payload.message[:1000]
        event_type = "simulation_run.retry_scheduled"
    else:
        run.status = "failed"
        run.completed_at = now
        run.last_error_code = payload.error_code
        run.last_error_message = payload.message[:1000]
        event_type = "simulation_run.failed"
    _clear_lease(run)
    await _append_event(
        session,
        run,
        event_type,
        {
            "error_code": payload.error_code,
            "retryable": payload.retryable,
            "attempt": run.attempt_count,
        },
    )
    await session.commit()
    return {"run_id": str(run.id), "status": run.status}


@router.post("/worker/runs/{run_id}/cancelled")
async def acknowledge_simulation_cancelled(
    run_id: UUID,
    payload: SimulationWorkerLease,
    principal: WorkerPrincipal = Depends(get_worker_principal),
    session: AsyncSession = Depends(get_session),
) -> dict[str, object]:
    run = await _owned_lease(session, principal, run_id, payload)
    if run.status != "cancelling" and run.cancel_requested_at is None:
        raise HTTPException(status_code=409, detail="No cancellation is pending.")
    run.status = "cancelled"
    run.completed_at = datetime.now(UTC)
    _clear_lease(run)
    await _append_event(session, run, "simulation_run.cancelled_confirmed")
    await session.commit()
    return {"run_id": str(run.id), "status": "cancelled"}
