# PENTAGON — Implementation Audit

**Audit date:** 12 December 2026  
**Repository:** [MsoliRoy/PENTAGON](https://github.com/MsoliRoy/PENTAGON)  
**Implementation branch:** feat/phase-1-foundation  
**Pull request:** [#1 — implementation foundation](https://github.com/MsoliRoy/PENTAGON/pull/1)

## 1. Initial repository state

The repository was empty when the implementation began: no application source, migrations, frontend, tests or CI configuration existed. There was no legacy implementation to preserve. The approved architecture and implementation are isolated on the feature branch; the pull request remains a draft.

## 2. Delivered foundation

### Identity and tenant security

- FastAPI application and asynchronous SQLAlchemy/PostgreSQL foundation.
- User, organisation, workspace and membership model.
- Argon2 password hashing and signed access tokens.
- Controlled first-owner provisioning; public self-registration disabled.
- Membership-based organisation and workspace discovery.
- Server-verified active request context.
- Role/permission catalogue with unknown roles denied by default.
- PostgreSQL RLS and forced RLS for tenant-owned records.
- Narrow SECURITY DEFINER authentication lookup.
- Separate migration and runtime database credentials.
- Non-root API container, health and readiness endpoints.

### Executive command centre

- Next.js App Router and TypeScript application.
- HTTP-only session cookie; token stays on the server.
- Organisation/workspace selector with verified context.
- Same-origin server-side API bridge; bearer token and workspace headers are attached server-side.
- Overview, Objectives, Agent Workforce, Approvals, Activity, Integrations and Settings routes.
- Responsive navy/gold interface and context-verification gate.

### Work and registry domain

- Workspace-scoped objectives and tasks with explicit state transitions.
- Role-guarded objective/task creation, assignment and updates.
- Validation of user and advisory-agent task assignment against active workspace membership.
- Agent registry restricted to advisory mode with no granted tools.
- Requested tools are metadata only.
- Append-only audit events; runtime application role has select/insert only.

### Policy and approvals

- Explicit workspace-scoped policy rules, unique by action key.
- Fail-closed evaluation: no enabled policy rule means denial.
- Explicit deny and require-approval policy outcomes.
- Approval requests bind a canonical JSON payload to a SHA-256 digest.
- Approval requests snapshot approver roles and requester self-approval settings.
- High and critical risks require at least two distinct approvals.
- Approver role checks, requester self-approval protection and bounded expiry.
- Approval decisions are insert-only for the runtime application role.
- Approval is a governance record, not an execution command.

### Agent run control plane

- Run requests are idempotent and bound to an active assigned agent/task.
- Run admission creates a digest-bound approval request; only an approved request queues the run.
- Owner-created worker credentials are workspace-scoped; only token hashes are stored.
- Worker claim/lease/heartbeat/start/complete/fail/cancel routes are implemented with per-run authority revalidation, bounded attempts, deadlines and append-only run events.
- Agent Workforce UI supports task assignment, run admission, run-event inspection, cancellation and owner-only one-time worker credential display/revocation.
- Worker input/output payloads reject credential-like keys; worker failure messages are redacted before persistence.
- No worker process, LLM/provider invocation, shell, tool or external integration execution is deployed.

### Advisory executor

- Optional worker service under the Compose worker profile.
- Separate internal worker network; no database network attachment, Docker socket, shell tool API or external integration routes.
- Non-root container process, read-only root filesystem, no-new-privileges, all Linux capabilities dropped, bounded PIDs, memory and CPU.
- Ollama /api/chat adapter with JSON mode and no tool definitions; strict output schema and credential-text redaction.
- Worker renews leases, observes cancellation and reports structured results to the control plane.
- This is one long-lived service container, not a disposable per-run sandbox; model output is advisory and does not imply an external action occurred.

### Advisory worker and provider adapters

- An opt-in Python worker polls only approved runs and uses the authenticated lease/heartbeat protocol.
- Ollama and OpenAI-compatible providers are supported through a text-only adapter. Provider keys remain in the worker environment.
- Provider requests never include tool definitions; no shell, browser or external integrations are available.
- Run results include bounded advisory text, usage counts and latency. Workspace-scoped append-only model usage records are persisted once per completed run. This is reported telemetry, not invoice-grade cost accounting. Tasks are not auto-completed.
- Worker Compose profile uses a non-root user, read-only filesystem, no Linux capabilities, no-new-privileges and memory/CPU/process limits.
- Mock-transport tests validate provider responses, URL restrictions and retry classification.

## 3. Verification

The CI workflow uses PostgreSQL 17 and covers:

- Alembic migration validation through the current Phase 5 schema.
- Ruff linting.
- Unit and PostgreSQL-backed HTTP integration tests.
- Frontend TypeScript type-check and production build.
- API and command-centre container builds.
- Isolated Docker Compose startup and API/web health checks.

The Phase 1–4 backend and approval workflow have passed the pipeline on the current implementation history. The server-side BFF routes and the first connected module implementation have also passed their respective CI runs. Final acceptance of the latest UI/context-gating commit is subject to the active branch CI checks.

## 4. Security and operating boundaries

1. User and workspace access is derived from active memberships; client headers alone cannot establish authority.
2. PostgreSQL RLS is defence in depth and is backed by explicit organisation/workspace filters in application queries.
3. Session credentials are HTTP-only and forwarded only by server-side code.
4. Agent registry activation does not create a worker or grant tools.
5. Missing policy denies an action. Approval status is never treated as a command to execute.
6. The eventual worker must revalidate active policy, approval status, expiry, payload digest, tool scope and service identity immediately before side effects.
7. Secrets must not be embedded in policy payloads, audit metadata, prompts or agent manifests.

## 5. Remaining release gates

- Per-run disposable execution isolation, stronger egress allowlisting and enforceable provider/token/cost budgets. The initial advisory worker is a long-lived restricted container, not a per-run sandbox.
- Tool permission architecture: per-agent/per-run allowlists, approval-gated grant changes and sandbox boundaries.
- Expanded model gateway: multiple provider adapters, cloud/local routing, budgets, fallback and usage/latency accounting.
- Session lifecycle: refresh-token rotation, revocation, MFA, account recovery and privileged step-up.
- Operational readiness: secret manager, TLS, rate limiting, monitoring, alerting, backups, restore drills, incident response and deployment controls.
- Independent security review, threat modelling, penetration testing and production acceptance.

## 6. Next implementation sequence

1. Validate Phase 6 worker integration and deploy the local Ollama endpoint safely.
2. Add per-run disposable isolation, provider budgets and model usage accounting.
3. Add scoped tool integrations and secret handoff behind new approval policies.
4. Complete enterprise session, deployment, monitoring and operational hardening before production release.

## 7. Release disposition

**Not production-ready.** The delivered work includes a restricted text-only advisory worker that is opt-in and not started by the default stack. No unrestricted tool execution or external side-effect capability is enabled.
