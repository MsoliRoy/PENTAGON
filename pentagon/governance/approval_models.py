from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from pentagon.core.database import Base


class PolicyRule(Base):
    __tablename__ = "policy_rules"
    __table_args__ = (
        UniqueConstraint("organisation_id", "workspace_id", "action_key", name="uq_policy_rule_workspace_action"),
        CheckConstraint("effect IN ('require_approval', 'deny')", name="ck_policy_rule_effect"),
        CheckConstraint("risk_level IN ('low', 'medium', 'high', 'critical')", name="ck_policy_rule_risk"),
        CheckConstraint("required_approvals BETWEEN 1 AND 3", name="ck_policy_rule_approvals"),
        CheckConstraint("approval_ttl_minutes BETWEEN 5 AND 10080", name="ck_policy_rule_ttl"),
        Index("ix_policy_rules_workspace_enabled", "workspace_id", "enabled"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    organisation_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("organisations.id"), nullable=False)
    workspace_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("workspaces.id"), nullable=False)
    created_by: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
    action_key: Mapped[str] = mapped_column(String(120), nullable=False)
    effect: Mapped[str] = mapped_column(String(24), nullable=False, default="require_approval")
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, default="medium")
    required_approvals: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    approver_roles: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    allow_requester_approval: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    approval_ttl_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=60)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())


class ApprovalRequest(Base):
    __tablename__ = "approval_requests"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'approved', 'rejected', 'expired', 'cancelled')", name="ck_approval_request_status"),
        CheckConstraint("risk_level IN ('low', 'medium', 'high', 'critical')", name="ck_approval_request_risk"),
        CheckConstraint("required_approvals BETWEEN 1 AND 3", name="ck_approval_request_count"),
        Index("ix_approval_requests_workspace_status", "workspace_id", "status", "created_at"),
        Index("ix_approval_requests_policy", "policy_rule_id"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    organisation_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("organisations.id"), nullable=False)
    workspace_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("workspaces.id"), nullable=False)
    policy_rule_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("policy_rules.id"), nullable=False)
    requested_by: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
    action_key: Mapped[str] = mapped_column(String(120), nullable=False)
    resource_type: Mapped[str] = mapped_column(String(80), nullable=False)
    resource_id: Mapped[UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    title: Mapped[str] = mapped_column(String(240), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    action_payload: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False)
    required_approvals: Mapped[int] = mapped_column(Integer, nullable=False)
    approver_roles_snapshot: Mapped[list[str]] = mapped_column(JSON, nullable=False, default=list)
    allow_requester_approval_snapshot: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="pending")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class ApprovalDecision(Base):
    __tablename__ = "approval_decisions"
    __table_args__ = (
        UniqueConstraint("approval_request_id", "decided_by", name="uq_approval_decision_actor"),
        CheckConstraint("decision IN ('approved', 'rejected')", name="ck_approval_decision_value"),
        Index("ix_approval_decisions_request", "approval_request_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    organisation_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("organisations.id"), nullable=False)
    workspace_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("workspaces.id"), nullable=False)
    approval_request_id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("approval_requests.id"), nullable=False)
    decided_by: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False)
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    comment: Mapped[str | None] = mapped_column(String(2000), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, server_default=func.now())
