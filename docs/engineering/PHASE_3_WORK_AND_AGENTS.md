# Phase 3 — Objectives, Tasks, Agent Registry and Audit

## Delivered scope

Phase 3 provides the first persistent orchestration domain slice.

### Objectives and tasks

- Workspace-scoped objective create, list, read and update endpoints.
- Objective lifecycle: draft, active, on hold, completed and cancelled, with explicit transition rules.
- Workspace-scoped task creation/listing and task status/assignment updates.
- Task lifecycle: planned, queued, in progress, blocked, completed and cancelled.
- A completed objective cannot be closed while non-terminal tasks remain.
- User assignment is validated against active workspace membership.
- Agent assignment is limited to an active advisory-only agent in the same workspace.
- Every create/update event is recorded in the workspace audit stream within the same database transaction.

### Agent registry

- Workspace-scoped agent registration and update.
- Agent key uniqueness per workspace.
- Capability and requested-tool manifests.
- The registry enforces execution_mode=advisory and an empty tool_grants list.
- Requested tools are descriptive metadata only. Registration or activation cannot create a worker or authorise an external side effect.

### Audit

- Workspace-scoped event query with resource filtering.
- Actor, event type, resource, timestamp and metadata captured.
- Runtime role has select/insert access only; no update or delete grant.

## API surface

- GET/POST /api/v1/objectives
- GET/PATCH /api/v1/objectives/{objective_id}
- GET/POST /api/v1/objectives/{objective_id}/tasks
- GET /api/v1/tasks
- PATCH /api/v1/tasks/{task_id}
- GET/POST /api/v1/agents
- PATCH /api/v1/agents/{agent_id}
- GET /api/v1/audit/events

All domain routes require a verified organisation/workspace context and relevant RBAC permissions. PostgreSQL RLS independently enforces tenant boundaries.

## Validation

PostgreSQL-backed HTTP integration tests exercise objective/task/agent workflows, role denials, audit writes and advisory-only agent restrictions. CI runs migration validation, Ruff, backend tests, web type-check/build, container builds and isolated Compose readiness checks.

## Explicit non-goals

This phase does not include a task scheduler, agent worker, model invocation, arbitrary shell access, tool execution, integration execution, secrets handoff or autonomous side effects. Those belong to the separately controlled runtime phase.
