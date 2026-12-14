from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from pentagon.runtime.schemas import _reject_credential_fields

ScenarioType = Literal["trade", "tax-investment"]
SimulationStatus = Literal[
    "awaiting_approval",
    "queued",
    "claimed",
    "running",
    "cancelling",
    "reconciliation_required",
    "completed",
    "failed",
    "cancelled",
]


class ScenarioCreate(BaseModel):
    scenario_key: str = Field(min_length=3, max_length=80, pattern=r"^[a-z][a-z0-9-]*$")
    title: str = Field(min_length=3, max_length=200)
    description: str = Field(default="", max_length=4000)


class ScenarioRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    scenario_key: str
    title: str
    description: str
    status: str
    created_at: datetime
    updated_at: datetime


class ScenarioVersionCreate(BaseModel):
    scenario_type: ScenarioType
    specification: dict[str, object] = Field(default_factory=dict)

    @field_validator("specification")
    @classmethod
    def validate_specification(cls, value: dict[str, object]) -> dict[str, object]:
        _reject_credential_fields(value)
        if value:
            raise ValueError(
                "The first Mesa worker release accepts only the versioned built-in "
                "synthetic model defaults; custom parameters are not enabled."
            )
        return value


class ScenarioVersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    scenario_id: UUID
    version: int
    scenario_type: ScenarioType
    specification: dict[str, object]
    specification_hash: str
    is_published: bool
    created_at: datetime


class SimulationRunCreate(BaseModel):
    scenario_version_id: UUID
    idempotency_key: str = Field(
        min_length=8,
        max_length=128,
        pattern=r"^[A-Za-z0-9._:-]+$",
    )
    seed: int = Field(default=42, ge=0, le=2147483647)
    steps: int = Field(default=12, ge=1, le=1000)


class SimulationRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    scenario_id: UUID
    scenario_version_id: UUID
    requested_by: UUID
    approval_request_id: UUID | None
    idempotency_key: str
    request_hash: str
    scenario_type: ScenarioType
    seed: int
    steps: int
    manifest: dict[str, object]
    manifest_hash: str
    status: SimulationStatus
    attempt_count: int
    max_attempts: int
    hard_deadline_at: datetime
    lease_generation: int
    lease_expires_at: datetime | None
    heartbeat_at: datetime | None
    cancel_requested_at: datetime | None
    last_error_code: str | None
    last_error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class SimulationRunEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    attempt_generation: int
    sequence: int
    event_type: str
    payload: dict[str, object]
    created_at: datetime


class SimulationResultRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    accepted_attempt_generation: int
    manifest_hash: str
    result_hash: str
    result_payload: dict[str, object]
    accepted_at: datetime


class SimulationWorkerCredentialCreate(BaseModel):
    name: str = Field(min_length=3, max_length=120)


class SimulationWorkerCredentialRead(BaseModel):
    id: UUID
    name: str
    worker_kind: Literal["simulation"]
    is_active: bool
    last_used_at: datetime | None
    created_at: datetime


class SimulationWorkerCredentialUpdate(BaseModel):
    is_active: bool


class SimulationWorkerCredentialCreated(BaseModel):
    id: UUID
    name: str
    worker_kind: Literal["simulation"]
    is_active: bool
    created_at: datetime
    token: str


class SimulationWorkerClaimRequest(BaseModel):
    worker_instance_id: str = Field(
        min_length=3,
        max_length=120,
        pattern=r"^[A-Za-z0-9._:-]+$",
    )
    lease_seconds: int = Field(default=60, ge=15, le=300)


class SimulationWorkerClaimedRun(BaseModel):
    id: UUID
    scenario_type: ScenarioType
    seed: int
    steps: int
    manifest: dict[str, object]
    manifest_hash: str
    attempt: int
    lease_generation: int
    lease_token: str
    lease_expires_at: datetime
    hard_deadline_at: datetime


class SimulationWorkerClaimResponse(BaseModel):
    run: SimulationWorkerClaimedRun | None


class SimulationWorkerLease(BaseModel):
    worker_instance_id: str = Field(
        min_length=3,
        max_length=120,
        pattern=r"^[A-Za-z0-9._:-]+$",
    )
    lease_token: str = Field(min_length=32, max_length=256)
    lease_generation: int = Field(ge=1)


class SimulationWorkerHeartbeatResponse(BaseModel):
    run_id: UUID
    lease_generation: int
    lease_expires_at: datetime
    cancel_requested: bool


class SimulationWorkerComplete(SimulationWorkerLease):
    result_payload: dict[str, object] = Field(default_factory=dict)

    @field_validator("result_payload")
    @classmethod
    def validate_result_payload(cls, value: dict[str, object]) -> dict[str, object]:
        return _reject_credential_fields(value)


class SimulationWorkerFail(SimulationWorkerLease):
    error_code: str = Field(
        min_length=2,
        max_length=80,
        pattern=r"^[a-zA-Z0-9_.-]+$",
    )
    message: str = Field(min_length=2, max_length=1000)
    retryable: bool = False


class SimulationReconcileRequest(BaseModel):
    resolution: Literal["retry", "failed", "cancelled"]
    provider_stopped_confirmed: bool
    evidence_reference: str = Field(min_length=8, max_length=1000)
    reason: str = Field(min_length=10, max_length=2000)
