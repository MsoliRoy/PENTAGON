from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel

from pentagon.runtime.schemas import WorkspaceTokenBudgetRead


class EngineeringRunMetrics(BaseModel):
    reporting_scope: Literal["created_at_window"]
    total: int
    awaiting_approval: int
    queued: int
    claimed: int
    running: int
    succeeded: int
    failed: int
    cancelled: int
    completed_attempts: int
    terminal: int
    success_rate_excludes_cancelled: bool
    success_rate_pct: float | None
    average_duration_ms: float | None


class EngineeringUsageModelMetrics(BaseModel):
    provider: str
    model: str
    events: int
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    average_latency_ms: float | None


class EngineeringDailyUsageMetrics(BaseModel):
    day: str
    events: int
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int


class EngineeringUsageMetrics(BaseModel):
    reporting_scope: Literal["created_at_window"]
    events: int
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    average_latency_ms: float | None
    telemetry_coverage_pct: float | None
    sources: dict[str, int]
    source_groups_total: int
    source_groups_returned: int
    source_groups_truncated: bool
    source_group_limit: int
    by_provider_model: list[EngineeringUsageModelMetrics]
    provider_model_groups_total: int
    provider_model_groups_returned: int
    provider_model_groups_truncated: bool
    provider_model_group_limit: int
    daily: list[EngineeringDailyUsageMetrics]
    monetary_cost_status: str
    monetary_cost_authority: str


class EngineeringTaskMetrics(BaseModel):
    reporting_scope: Literal["workspace_lifetime"]
    total: int
    planned: int
    queued: int
    in_progress: int
    blocked: int
    completed: int
    cancelled: int
    overdue: int
    completed_in_window: int
    completed_in_window_days: int
    completed_in_window_basis: Literal["updated_at"]


class EngineeringAgentMetrics(BaseModel):
    agent_id: UUID
    name: str
    status: str
    runs: int
    succeeded: int
    failed: int
    cancelled: int
    terminal: int
    total_tokens: int
    average_latency_ms: float | None
    success_rate_pct: float | None


class EngineeringMetricsRead(BaseModel):
    generated_at: datetime
    window_days: int
    runs: EngineeringRunMetrics
    usage: EngineeringUsageMetrics
    tasks: EngineeringTaskMetrics
    agents_registered: int
    agents_active: int
    agents_window_days: int
    agents_returned: int
    agents_truncated: bool
    agent_list_limit: int
    agents: list[EngineeringAgentMetrics]
    budget: WorkspaceTokenBudgetRead
