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
  event_type: string;
  resource_type: string;
  resource_id: string;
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
