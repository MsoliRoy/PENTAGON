import math
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

RunStatus = Literal[
    "awaiting_approval", "queued", "claimed", "running",
    "succeeded", "failed", "cancelled",
]


def _reject_credential_fields(value: dict[str, object]) -> dict[str, object]:
    sensitive_fragments = (
        "password", "secret", "token", "apikey", "privatekey",
        "credential", "authorization", "bearer", "signingkey",
    )

    def inspect(item: object) -> None:
        if isinstance(item, dict):
            for key, nested in item.items():
                if not isinstance(key, str):
                    raise ValueError("Payload object keys must be strings.")
                normalised_key = "".join(character for character in key.lower() if character.isalnum())
                usage_metadata_keys = {
                    "prompttokens",
                    "completiontokens",
                    "totaltokens",
                    "cachedtokens",
                }
                if (
                    normalised_key not in usage_metadata_keys
                    and any(fragment in normalised_key for fragment in sensitive_fragments)
                ):
                    raise ValueError("Payloads must not contain credentials or secrets.")
                inspect(nested)
        elif isinstance(item, list):
            for nested in item:
                inspect(nested)
        elif isinstance(item, float) and not math.isfinite(item):
            raise ValueError("Payloads must contain finite JSON numbers only.")
        elif item is not None and not isinstance(item, (str, int, float, bool)):
            raise ValueError("Payloads must contain JSON-compatible values only.")

    inspect(value)
    return value


class AgentRunCreate(BaseModel):
    task_id: UUID
    agent_id: UUID
    idempotency_key: str = Field(min_length=8, max_length=128, pattern=r"^[A-Za-z0-9._:-]+$")
    input_payload: dict[str, object] = Field(default_factory=dict)

    @field_validator("input_payload")
    @classmethod
    def validate_payload(cls, value: dict[str, object]) -> dict[str, object]:
        return _reject_credential_fields(value)


class AgentRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    organisation_id: UUID
    workspace_id: UUID
    task_id: UUID
    agent_id: UUID
    requested_by: UUID
    approval_request_id: UUID | None
    idempotency_key: str
    status: RunStatus
    input_payload: dict[str, object]
    input_hash: str
    output_payload: dict[str, object] | None
    attempt_count: int
    max_attempts: int
    max_runtime_seconds: int
    next_attempt_at: datetime | None
    hard_deadline_at: datetime
    worker_instance_id: str | None
    lease_expires_at: datetime | None
    heartbeat_at: datetime | None
    cancel_requested_at: datetime | None
    last_error_code: str | None
    last_error_message: str | None
    started_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class WorkerCredentialCreate(BaseModel):
    name: str = Field(min_length=3, max_length=120)


class WorkerCredentialRead(BaseModel):
    id: UUID
    name: str
    is_active: bool
    last_used_at: datetime | None
    created_at: datetime
    worker_kind: Literal["advisory", "simulation"] = "advisory"


class WorkerCredentialCreated(WorkerCredentialRead):
    token: str


class WorkerCredentialUpdate(BaseModel):
    is_active: bool


class WorkerPrincipal(BaseModel):
    model_config = ConfigDict(frozen=True)
    credential_id: UUID
    organisation_id: UUID
    workspace_id: UUID
    worker_kind: Literal["advisory", "simulation"] = "advisory"


class WorkerClaimRequest(BaseModel):
    worker_instance_id: str = Field(min_length=3, max_length=120, pattern=r"^[A-Za-z0-9._:-]+$")
    lease_seconds: int = Field(default=60, ge=15, le=300)


class WorkerClaimedRun(BaseModel):
    id: UUID
    task_id: UUID
    agent_id: UUID
    approval_request_id: UUID
    input_payload: dict[str, object]
    input_hash: str
    attempt: int
    max_attempts: int
    lease_token: str
    lease_expires_at: datetime
    hard_deadline_at: datetime
    tool_grants: list[str] = Field(default_factory=list)


class WorkerClaimResponse(BaseModel):
    run: WorkerClaimedRun | None


class WorkerLeaseRequest(BaseModel):
    worker_instance_id: str = Field(min_length=3, max_length=120, pattern=r"^[A-Za-z0-9._:-]+$")
    lease_token: str = Field(min_length=32, max_length=256)


class WorkerHeartbeatResponse(BaseModel):
    run_id: UUID
    lease_expires_at: datetime
    cancel_requested: bool


class WorkerCompleteRequest(WorkerLeaseRequest):
    output_payload: dict[str, object] = Field(default_factory=dict)

    @field_validator("output_payload")
    @classmethod
    def validate_output_payload(cls, value: dict[str, object]) -> dict[str, object]:
        return _reject_credential_fields(value)


class AgentRunEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    actor_user_id: UUID | None
    worker_credential_id: UUID | None
    worker_instance_id: str | None
    event_type: str
    metadata_json: dict[str, object]
    created_at: datetime


class WorkerFailRequest(WorkerLeaseRequest):
    error_code: str = Field(min_length=2, max_length=80, pattern=r"^[a-zA-Z0-9_.-]+$")
    message: str = Field(min_length=2, max_length=1000)
    retryable: bool = False


class ModelUsageEventRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    agent_id: UUID
    provider: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: int
    source: str
    created_at: datetime


class WorkspaceTokenBudgetRead(BaseModel):
    enabled: bool
    monthly_limit_tokens: int
    period_start: date
    reserved_tokens: int
    consumed_tokens: int
    remaining_tokens: int


class WorkspaceTokenBudgetUpdate(BaseModel):
    enabled: bool = True
    monthly_limit_tokens: int = Field(ge=10000, le=1000000000)
