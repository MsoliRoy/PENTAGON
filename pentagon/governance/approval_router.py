import hashlib
import json
from datetime import UTC, datetime, timedelta
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.core.database import get_session
from pentagon.core.request_context import RequestContext
from pentagon.governance.approval_models import ApprovalDecision, ApprovalRequest, PolicyRule
from pentagon.governance.approval_schemas import (
    ApprovalDecisionCreate,
    ApprovalDecisionRead,
    ApprovalRequestCreate,
    ApprovalRequestRead,
    PolicyRuleCreate,
    PolicyRuleRead,
    PolicyRuleUpdate,
)
from pentagon.governance.service import record_event
from pentagon.identity.dependencies import require_permission
from pentagon.runtime.service import sync_run_for_approval

router = APIRouter(tags=["policy", "approvals"])


def _payload_digest(payload: dict[str, object]) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def _to_approval_read(request: ApprovalRequest, decisions: list[ApprovalDecision]) -> ApprovalRequestRead:
    return ApprovalRequestRead(
        id=request.id,
        organisation_id=request.organisation_id,
        workspace_id=request.workspace_id,
        policy_rule_id=request.policy_rule_id,
        requested_by=request.requested_by,
        action_key=request.action_key,
        resource_type=request.resource_type,
        resource_id=request.resource_id,
        title=request.title,
        reason=request.reason,
        action_payload=request.action_payload,
        payload_hash=request.payload_hash,
        risk_level=request.risk_level,
        required_approvals=request.required_approvals,
        approver_roles_snapshot=request.approver_roles_snapshot,
        allow_requester_approval_snapshot=request.allow_requester_approval_snapshot,
        status=request.status,
        expires_at=request.expires_at,
        created_at=request.created_at,
        resolved_at=request.resolved_at,
        decisions=[
            ApprovalDecisionRead(
                id=item.id,
                decided_by=item.decided_by,
                decision=item.decision,
                comment=item.comment,
                created_at=item.created_at,
            )
            for item in decisions
        ],
    )


@router.get("/policy/rules", response_model=list[PolicyRuleRead])
async def list_policy_rules(
    context: RequestContext = Depends(require_permission("policy.manage")),
    session: AsyncSession = Depends(get_session),
) -> list[PolicyRule]:
    statement = select(PolicyRule).where(
        PolicyRule.organisation_id == context.organisation_id,
        PolicyRule.workspace_id == context.workspace_id,
    ).order_by(PolicyRule.action_key)
    return list((await session.scalars(statement)).all())


@router.post("/policy/rules", response_model=PolicyRuleRead, status_code=status.HTTP_201_CREATED)
async def create_policy_rule(
    payload: PolicyRuleCreate,
    context: RequestContext = Depends(require_permission("policy.manage")),
    session: AsyncSession = Depends(get_session),
) -> PolicyRule:
    existing = await session.scalar(select(PolicyRule.id).where(
        PolicyRule.organisation_id == context.organisation_id,
        PolicyRule.workspace_id == context.workspace_id,
        PolicyRule.action_key == payload.action_key,
    ))
    if existing is not None:
        raise HTTPException(status_code=409, detail="A policy rule already exists for this action.")
    rule = PolicyRule(
        organisation_id=context.organisation_id,
        workspace_id=context.workspace_id,
        created_by=context.user_id,
        action_key=payload.action_key,
        effect=payload.effect,
        risk_level=payload.risk_level,
        required_approvals=payload.required_approvals,
        approver_roles=payload.approver_roles,
        allow_requester_approval=payload.allow_requester_approval,
        approval_ttl_minutes=payload.approval_ttl_minutes,
        enabled=True,
    )
    session.add(rule)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=409, detail="A policy rule already exists for this action.") from None
    await record_event(
        session, context, event_type="policy.rule.created", resource_type="policy_rule",
        resource_id=rule.id, metadata={
            "action_key": rule.action_key, "effect": rule.effect,
            "risk_level": rule.risk_level, "required_approvals": rule.required_approvals,
        },
    )
    await session.flush()
    await session.refresh(rule)
    await session.commit()
    return rule


@router.patch("/policy/rules/{policy_rule_id}", response_model=PolicyRuleRead)
async def update_policy_rule(
    policy_rule_id: UUID,
    payload: PolicyRuleUpdate,
    context: RequestContext = Depends(require_permission("policy.manage")),
    session: AsyncSession = Depends(get_session),
) -> PolicyRule:
    rule = await session.scalar(select(PolicyRule).where(
        PolicyRule.id == policy_rule_id,
        PolicyRule.organisation_id == context.organisation_id,
        PolicyRule.workspace_id == context.workspace_id,
    ))
    if rule is None:
        raise HTTPException(status_code=404, detail="Policy rule not found.")
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        return rule
    for field, value in changes.items():
        if value is None:
            raise HTTPException(status_code=422, detail=f"{field} cannot be null.")
        setattr(rule, field, value)
    if not rule.approver_roles:
        raise HTTPException(status_code=422, detail="At least one approver role is required.")
    if rule.risk_level in {"high", "critical"} and rule.required_approvals < 2:
        raise HTTPException(status_code=422, detail="High and critical actions require at least two approvals.")
    await record_event(
        session, context, event_type="policy.rule.updated", resource_type="policy_rule",
        resource_id=rule.id, metadata={"fields": sorted(changes)},
    )
    await session.flush()
    await session.refresh(rule)
    await session.commit()
    return rule


@router.get("/approvals", response_model=list[ApprovalRequestRead])
async def list_approval_requests(
    request_status: str | None = Query(default=None, alias="status", max_length=24),
    limit: int = Query(default=50, ge=1, le=200),
    context: RequestContext = Depends(require_permission("approval.read")),
    session: AsyncSession = Depends(get_session),
) -> list[ApprovalRequestRead]:
    now = datetime.now(UTC)
    expiring = list((await session.scalars(
        select(ApprovalRequest).where(
            ApprovalRequest.organisation_id == context.organisation_id,
            ApprovalRequest.workspace_id == context.workspace_id,
            ApprovalRequest.status == "pending",
            ApprovalRequest.expires_at <= now,
        ).with_for_update()
    )).all())
    for expired in expiring:
        expired.status = "expired"
        expired.resolved_at = now
        await sync_run_for_approval(session, expired, actor_user_id=context.user_id)
        await record_event(
            session, context, event_type="approval.expired",
            resource_type="approval_request", resource_id=expired.id,
            metadata={"trigger": "approval_queue_read"},
        )
    if expiring:
        await session.flush()

    statement = select(ApprovalRequest).where(
        ApprovalRequest.organisation_id == context.organisation_id,
        ApprovalRequest.workspace_id == context.workspace_id,
    ).order_by(ApprovalRequest.created_at.desc()).limit(limit)
    if request_status:
        statement = statement.where(ApprovalRequest.status == request_status)
    requests = list((await session.scalars(statement)).all())
    if not requests:
        return []
    request_ids = [item.id for item in requests]
    decisions = list((await session.scalars(
        select(ApprovalDecision).where(
            ApprovalDecision.organisation_id == context.organisation_id,
            ApprovalDecision.workspace_id == context.workspace_id,
            ApprovalDecision.approval_request_id.in_(request_ids),
        ).order_by(ApprovalDecision.created_at)
    )).all())
    grouped: dict[UUID, list[ApprovalDecision]] = {}
    for decision in decisions:
        grouped.setdefault(decision.approval_request_id, []).append(decision)
    response = [_to_approval_read(item, grouped.get(item.id, [])) for item in requests]
    if expiring:
        await session.commit()
    return response


@router.get("/approvals/{approval_id}", response_model=ApprovalRequestRead)
async def get_approval_request(
    approval_id: UUID,
    context: RequestContext = Depends(require_permission("approval.read")),
    session: AsyncSession = Depends(get_session),
) -> ApprovalRequestRead:
    now = datetime.now(UTC)
    request = await session.scalar(select(ApprovalRequest).where(
        ApprovalRequest.id == approval_id,
        ApprovalRequest.organisation_id == context.organisation_id,
        ApprovalRequest.workspace_id == context.workspace_id,
    ))
    if request is None:
        raise HTTPException(status_code=404, detail="Approval request not found.")
    decisions = list((await session.scalars(
        select(ApprovalDecision).where(
            ApprovalDecision.approval_request_id == request.id,
            ApprovalDecision.organisation_id == context.organisation_id,
            ApprovalDecision.workspace_id == context.workspace_id,
        ).order_by(ApprovalDecision.created_at)
    )).all())
    if request.status == "pending" and request.expires_at <= now:
        request.status = "expired"
        request.resolved_at = now
        await sync_run_for_approval(session, request, actor_user_id=context.user_id)
        await record_event(
            session, context, event_type="approval.expired",
            resource_type="approval_request", resource_id=request.id,
            metadata={"trigger": "approval_detail_read"},
        )
        await session.flush()
        response = _to_approval_read(request, decisions)
        await session.commit()
        return response
    return _to_approval_read(request, decisions)


@router.post("/approvals", response_model=ApprovalRequestRead, status_code=status.HTTP_201_CREATED)
async def create_approval_request(
    payload: ApprovalRequestCreate,
    context: RequestContext = Depends(require_permission("approval.request")),
    session: AsyncSession = Depends(get_session),
) -> ApprovalRequestRead:
    rule = await session.scalar(select(PolicyRule).where(
        PolicyRule.organisation_id == context.organisation_id,
        PolicyRule.workspace_id == context.workspace_id,
        PolicyRule.action_key == payload.action_key,
        PolicyRule.enabled.is_(True),
    ))
    if rule is None:
        raise HTTPException(status_code=403, detail="No enabled policy rule exists for this action; policy evaluation denied it.")
    if rule.effect == "deny":
        await record_event(
            session, context, event_type="policy.action.denied", resource_type="policy_rule",
            resource_id=rule.id, metadata={"action_key": payload.action_key, "reason": "explicit_deny"},
        )
        await session.commit()
        raise HTTPException(status_code=403, detail="The active policy explicitly denies this action.")
    try:
        digest = _payload_digest(payload.payload)
        encoded_payload = json.dumps(payload.payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Approval payload must contain JSON-compatible values.") from None
    if len(encoded_payload.encode("utf-8")) > 32768:
        raise HTTPException(status_code=413, detail="Approval payload exceeds the 32 KiB limit.")

    now = datetime.now(UTC)
    request = ApprovalRequest(
        organisation_id=context.organisation_id,
        workspace_id=context.workspace_id,
        policy_rule_id=rule.id,
        requested_by=context.user_id,
        action_key=payload.action_key,
        resource_type=payload.resource_type,
        resource_id=payload.resource_id,
        title=payload.title.strip(),
        reason=payload.reason.strip(),
        action_payload=payload.payload,
        payload_hash=digest,
        risk_level=rule.risk_level,
        required_approvals=rule.required_approvals,
        approver_roles_snapshot=rule.approver_roles,
        allow_requester_approval_snapshot=rule.allow_requester_approval,
        status="pending",
        expires_at=now + timedelta(minutes=rule.approval_ttl_minutes),
    )
    session.add(request)
    await session.flush()
    await record_event(
        session, context, event_type="approval.requested", resource_type="approval_request",
        resource_id=request.id, metadata={
            "action_key": request.action_key, "risk_level": request.risk_level,
            "required_approvals": request.required_approvals, "payload_hash": request.payload_hash,
        },
    )
    await session.flush()
    await session.refresh(request)
    await session.commit()
    return _to_approval_read(request, [])


@router.post("/approvals/{approval_id}/cancel", response_model=ApprovalRequestRead)
async def cancel_approval_request(
    approval_id: UUID,
    context: RequestContext = Depends(require_permission("approval.cancel")),
    session: AsyncSession = Depends(get_session),
) -> ApprovalRequestRead:
    request = await session.scalar(select(ApprovalRequest).where(
        ApprovalRequest.id == approval_id,
        ApprovalRequest.organisation_id == context.organisation_id,
        ApprovalRequest.workspace_id == context.workspace_id,
    ).with_for_update())
    if request is None:
        raise HTTPException(status_code=404, detail="Approval request not found.")
    if request.status != "pending":
        raise HTTPException(status_code=409, detail=f"Approval request is already {request.status}.")
    roles = {context.organisation_role, context.workspace_role}
    if request.requested_by != context.user_id and not roles.intersection({"owner", "admin"}):
        raise HTTPException(
            status_code=403,
            detail="Only the requester or a workspace owner/admin can cancel this request.",
        )
    request.status = "cancelled"
    request.resolved_at = datetime.now(UTC)
    await sync_run_for_approval(session, request, actor_user_id=context.user_id)
    await record_event(
        session, context, event_type="approval.cancelled",
        resource_type="approval_request", resource_id=request.id,
    )
    await session.flush()
    await session.refresh(request)
    decisions = list((await session.scalars(
        select(ApprovalDecision).where(
            ApprovalDecision.approval_request_id == request.id,
            ApprovalDecision.organisation_id == context.organisation_id,
            ApprovalDecision.workspace_id == context.workspace_id,
        ).order_by(ApprovalDecision.created_at)
    )).all())
    response = _to_approval_read(request, decisions)
    await session.commit()
    return response


@router.post("/approvals/{approval_id}/decisions", response_model=ApprovalRequestRead)
async def decide_approval_request(
    approval_id: UUID,
    payload: ApprovalDecisionCreate,
    context: RequestContext = Depends(require_permission("approval.decide")),
    session: AsyncSession = Depends(get_session),
) -> ApprovalRequestRead:
    request = await session.scalar(select(ApprovalRequest).where(
        ApprovalRequest.id == approval_id,
        ApprovalRequest.organisation_id == context.organisation_id,
        ApprovalRequest.workspace_id == context.workspace_id,
    ).with_for_update())
    if request is None:
        raise HTTPException(status_code=404, detail="Approval request not found.")
    if request.status != "pending":
        raise HTTPException(status_code=409, detail=f"Approval request is already {request.status}.")
    rule = await session.scalar(select(PolicyRule).where(
        PolicyRule.id == request.policy_rule_id,
        PolicyRule.organisation_id == context.organisation_id,
        PolicyRule.workspace_id == context.workspace_id,
    ))
    if rule is None or not rule.enabled or rule.effect != "require_approval":
        request.status = "cancelled"
        request.resolved_at = datetime.now(UTC)
        await sync_run_for_approval(session, request, actor_user_id=context.user_id)
        await record_event(
            session, context, event_type="approval.invalidated",
            resource_type="approval_request", resource_id=request.id,
            metadata={"reason": "governing_policy_inactive"},
        )
        await session.flush()
        await session.commit()
        raise HTTPException(
            status_code=409,
            detail="The governing policy is no longer active; this request was cancelled.",
        )
    now = datetime.now(UTC)
    if request.expires_at <= now:
        request.status = "expired"
        request.resolved_at = now
        await sync_run_for_approval(session, request, actor_user_id=context.user_id)
        await record_event(
            session, context, event_type="approval.expired",
            resource_type="approval_request", resource_id=request.id,
        )
        await session.flush()
        await session.refresh(request)
        await session.commit()
        raise HTTPException(status_code=409, detail="Approval request has expired.")
    if _payload_digest(request.action_payload) != request.payload_hash:
        request.status = "cancelled"
        request.resolved_at = now
        await sync_run_for_approval(session, request, actor_user_id=context.user_id)
        await record_event(
            session, context, event_type="approval.integrity_failed",
            resource_type="approval_request", resource_id=request.id,
        )
        await session.flush()
        await session.commit()
        raise HTTPException(
            status_code=409,
            detail="Approval payload integrity check failed; this request was cancelled.",
        )
    if request.requested_by == context.user_id and not request.allow_requester_approval_snapshot:
        raise HTTPException(status_code=403, detail="The requester cannot approve their own request.")
    roles = {context.organisation_role, context.workspace_role}
    if not roles.intersection(request.approver_roles_snapshot):
        raise HTTPException(status_code=403, detail="The current role is not an authorised approver.")
    already_decided = await session.scalar(select(ApprovalDecision.id).where(
        ApprovalDecision.approval_request_id == request.id,
        ApprovalDecision.decided_by == context.user_id,
    ))
    if already_decided is not None:
        raise HTTPException(status_code=409, detail="This approver has already recorded a decision.")

    session.add(ApprovalDecision(
        organisation_id=context.organisation_id,
        workspace_id=context.workspace_id,
        approval_request_id=request.id,
        decided_by=context.user_id,
        decision=payload.decision,
        comment=payload.comment,
    ))
    if payload.decision == "rejected":
        request.status = "rejected"
        request.resolved_at = now
    else:
        prior_count = int(await session.scalar(
            select(func.count()).select_from(ApprovalDecision).where(
                ApprovalDecision.approval_request_id == request.id,
                ApprovalDecision.decision == "approved",
            )
        ) or 0)
        if prior_count + 1 >= request.required_approvals:
            request.status = "approved"
            request.resolved_at = now

    await sync_run_for_approval(session, request, actor_user_id=context.user_id)
    await record_event(
        session, context, event_type=f"approval.{payload.decision}",
        resource_type="approval_request", resource_id=request.id,
        metadata={"required_approvals": request.required_approvals, "decision_comment_present": bool(payload.comment)},
    )
    await session.flush()
    await session.refresh(request)
    # Read decisions before commit: tenant RLS context is transaction-local.
    decisions = list((await session.scalars(
        select(ApprovalDecision).where(
            ApprovalDecision.approval_request_id == request.id,
            ApprovalDecision.organisation_id == context.organisation_id,
            ApprovalDecision.workspace_id == context.workspace_id,
        ).order_by(ApprovalDecision.created_at)
    )).all())
    response = _to_approval_read(request, decisions)
    await session.commit()
    return response
