from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

RiskLevel = Literal["low", "medium", "high", "critical"]
PolicyEffect = Literal["require_approval", "deny"]
ApproverRole = Literal["owner", "admin"]


class PolicyRuleCreate(BaseModel):
    action_key: str = Field(min_length=3, max_length=120, pattern=r"^[a-z][a-z0-9_.-]*$")
    effect: PolicyEffect = "require_approval"
    risk_level: RiskLevel = "medium"
    required_approvals: int = Field(default=1, ge=1, le=3)
    approver_roles: list[ApproverRole] = Field(default_factory=lambda: ["owner", "admin"])
    allow_requester_approval: bool = False
    approval_ttl_minutes: int = Field(default=60, ge=5, le=10080)

    @model_validator(mode="after")
    def validate_approval_configuration(self) -> "PolicyRuleCreate":
        if not self.approver_roles:
            raise ValueError("At least one approver role is required.")
        if self.risk_level in {"high", "critical"} and self.required_approvals < 2:
            raise ValueError("High and critical actions require at least two approvals.")
        return self


class PolicyRuleUpdate(BaseModel):
    effect: PolicyEffect | None = None
    risk_level: RiskLevel | None = None
    required_approvals: int | None = Field(default=None, ge=1, le=3)
    approver_roles: list[ApproverRole] | None = None
    allow_requester_approval: bool | None = None
    approval_ttl_minutes: int | None = Field(default=None, ge=5, le=10080)
    enabled: bool | None = None


class PolicyRuleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    organisation_id: UUID
    workspace_id: UUID
    created_by: UUID
    action_key: str
    effect: str
    risk_level: str
    required_approvals: int
    approver_roles: list[str]
    allow_requester_approval: bool
    approval_ttl_minutes: int
    enabled: bool
    created_at: datetime
    updated_at: datetime


class ApprovalRequestCreate(BaseModel):
    action_key: str = Field(min_length=3, max_length=120, pattern=r"^[a-z][a-z0-9_.-]*$")
    resource_type: str = Field(min_length=2, max_length=80)
    resource_id: UUID | None = None
    title: str = Field(min_length=3, max_length=240)
    reason: str = Field(min_length=10, max_length=4000)
    payload: dict[str, object] = Field(default_factory=dict)


class ApprovalDecisionCreate(BaseModel):
    decision: Literal["approved", "rejected"]
    comment: str | None = Field(default=None, max_length=2000)


class ApprovalDecisionRead(BaseModel):
    id: UUID
    decided_by: UUID
    decision: str
    comment: str | None
    created_at: datetime


class ApprovalRequestRead(BaseModel):
    id: UUID
    organisation_id: UUID
    workspace_id: UUID
    policy_rule_id: UUID
    requested_by: UUID
    action_key: str
    resource_type: str
    resource_id: UUID | None
    title: str
    reason: str
    action_payload: dict[str, object]
    payload_hash: str
    risk_level: str
    required_approvals: int
    approver_roles_snapshot: list[str]
    allow_requester_approval_snapshot: bool
    status: str
    expires_at: datetime
    created_at: datetime
    resolved_at: datetime | None
    decisions: list[ApprovalDecisionRead] = Field(default_factory=list)
