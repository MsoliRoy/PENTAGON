export interface User {
  id: string;
  email: string;
  display_name: string;
}

export interface Organisation {
  id: string;
  kind: string;
  legal_name: string;
  slug: string;
}

export interface Workspace {
  id: string;
  organisation_id: string;
  name: string;
  slug: string;
  workspace_type: string;
}

export interface ActiveContext {
  user_id: string;
  organisation_id: string;
  workspace_id: string;
  organisation_role: string;
  workspace_role: string;
  permissions: string[];
}

export interface SessionPayload {
  user: User;
  organisations: Organisation[];
}

export type Priority = "low" | "normal" | "high" | "critical";
export type ObjectiveStatus = "draft" | "active" | "on_hold" | "completed" | "cancelled";
export type TaskStatus = "planned" | "queued" | "in_progress" | "blocked" | "completed" | "cancelled";
export type AgentStatus = "draft" | "active" | "paused" | "retired";

export interface Objective {
  id: string;
  organisation_id: string;
  workspace_id: string;
  created_by: string;
  title: string;
  description: string | null;
  status: ObjectiveStatus;
  priority: Priority;
  due_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface Task {
  id: string;
  organisation_id: string;
  workspace_id: string;
  objective_id: string;
  created_by: string;
  assigned_user_id: string | null;
  assigned_agent_id: string | null;
  title: string;
  description: string | null;
  status: TaskStatus;
  priority: Priority;
  position: number;
  dependencies: string[];
  due_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface Agent {
  id: string;
  organisation_id: string;
  workspace_id: string;
  created_by: string;
  agent_key: string;
  name: string;
  description: string | null;
  version: string;
  status: AgentStatus;
  execution_mode: "advisory";
  capabilities: string[];
  requested_tools: string[];
  tool_grants: string[];
  created_at: string;
  updated_at: string;
}

export interface AuditEvent {
  id: string;
  organisation_id: string;
  workspace_id: string;
  actor_user_id: string;
  actor_display_name: string | null;
  event_type: string;
  resource_type: string;
  resource_id: string;
  correlation_id: string | null;
  metadata: Record<string, unknown>;
  created_at: string;
}

export interface PolicyRule {
  id: string;
  organisation_id: string;
  workspace_id: string;
  created_by: string;
  action_key: string;
  effect: "require_approval" | "deny";
  risk_level: "low" | "medium" | "high" | "critical";
  required_approvals: number;
  approver_roles: string[];
  allow_requester_approval: boolean;
  approval_ttl_minutes: number;
  enabled: boolean;
  created_at: string;
  updated_at: string;
}

export interface ApprovalDecision {
  id: string;
  decided_by: string;
  decision: "approved" | "rejected";
  comment: string | null;
  created_at: string;
}

export interface ApprovalRequest {
  id: string;
  organisation_id: string;
  workspace_id: string;
  policy_rule_id: string;
  requested_by: string;
  action_key: string;
  resource_type: string;
  resource_id: string | null;
  title: string;
  reason: string;
  action_payload: Record<string, unknown>;
  payload_hash: string;
  risk_level: "low" | "medium" | "high" | "critical";
  required_approvals: number;
  approver_roles_snapshot: string[];
  allow_requester_approval_snapshot: boolean;
  status: "pending" | "approved" | "rejected" | "expired" | "cancelled";
  expires_at: string;
  created_at: string;
  resolved_at: string | null;
  decisions: ApprovalDecision[];
}

export type AgentRunStatus = "awaiting_approval" | "queued" | "claimed" | "running" | "succeeded" | "failed" | "cancelled";

export interface AgentRun {
  id: string;
  organisation_id: string;
  workspace_id: string;
  task_id: string;
  agent_id: string;
  requested_by: string;
  approval_request_id: string | null;
  idempotency_key: string;
  status: AgentRunStatus;
  input_payload: Record<string, unknown>;
  input_hash: string;
  output_payload: Record<string, unknown> | null;
  attempt_count: number;
  max_attempts: number;
  max_runtime_seconds: number;
  next_attempt_at: string | null;
  hard_deadline_at: string;
  worker_instance_id: string | null;
  lease_expires_at: string | null;
  heartbeat_at: string | null;
  cancel_requested_at: string | null;
  last_error_code: string | null;
  last_error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface WorkerCredential {
  id: string;
  name: string;
  is_active: boolean;
  last_used_at: string | null;
  created_at: string;
}

export interface WorkerCredentialCreated extends WorkerCredential {
  token: string;
}

export interface AgentRunEvent {
  id: string;
  actor_user_id: string | null;
  worker_credential_id: string | null;
  worker_instance_id: string | null;
  event_type: string;
  metadata_json: Record<string, unknown>;
  created_at: string;
}

export type IntegrationStatus = "draft" | "active" | "disabled";
export type IntegrationCategory =
  | "engineering"
  | "family_office"
  | "source_control"
  | "model_provider"
  | "other";

export interface IntegrationRecord {
  id: string;
  organisation_id: string;
  workspace_id: string;
  created_by: string;
  name: string;
  provider_key: string;
  category: IntegrationCategory;
  service_identity: string | null;
  secret_reference: string | null;
  notes: string;
  status: IntegrationStatus;
  created_at: string;
  updated_at: string;
}

export type ScenarioType = "trade" | "tax-investment";
export type SimulationStatus =
  | "awaiting_approval"
  | "queued"
  | "claimed"
  | "running"
  | "cancelling"
  | "reconciliation_required"
  | "completed"
  | "failed"
  | "cancelled";

export interface ForesightScenario {
  id: string;
  scenario_key: string;
  title: string;
  description: string;
  status: string;
  created_at: string;
  updated_at: string;
}

export interface ForesightScenarioVersion {
  id: string;
  scenario_id: string;
  version: number;
  scenario_type: ScenarioType;
  specification: Record<string, unknown>;
  specification_hash: string;
  is_published: boolean;
  created_at: string;
}

export interface SimulationRun {
  id: string;
  scenario_id: string;
  scenario_version_id: string;
  requested_by: string;
  approval_request_id: string | null;
  idempotency_key: string;
  request_hash: string;
  scenario_type: ScenarioType;
  seed: number;
  steps: number;
  manifest: Record<string, unknown>;
  manifest_hash: string;
  status: SimulationStatus;
  attempt_count: number;
  max_attempts: number;
  hard_deadline_at: string;
  lease_generation: number;
  lease_expires_at: string | null;
  heartbeat_at: string | null;
  cancel_requested_at: string | null;
  last_error_code: string | null;
  last_error_message: string | null;
  started_at: string | null;
  completed_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface SimulationRunEvent {
  id: string;
  attempt_generation: number;
  sequence: number;
  event_type: string;
  payload: Record<string, unknown>;
  created_at: string;
}

export interface SimulationResult {
  id: string;
  accepted_attempt_generation: number;
  manifest_hash: string;
  result_hash: string;
  result_payload: Record<string, unknown>;
  accepted_at: string;
}
