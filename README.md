# PENTAGON

**Executive Intelligence & Group-Wide AI Orchestration Platform**

PENTAGON is the central intelligence, orchestration and execution-control platform for Roy AI Group. It connects a private Personal Executive environment with a governed Group Headquarters while keeping organisational data and permissions isolated.

## Approved architecture

- Hybrid deployment: local development/light inference with cloud services where required.
- Progressive autonomy: observe, recommend, perform only explicitly authorised work, and escalate consequential decisions.
- Unified command centre with separately scoped personal and corporate workspaces.
- Central orchestration with distributed, permission-bounded execution.
- Modular monolith first; extract services only when operationally justified.

## Implementation status

The current feature branch implements and CI-verifies the identity foundation, executive command-centre shell, workspace-scoped objectives/tasks, advisory agent registry, audit stream, fail-closed workspace policy rules and multi-person approval records. The Objectives, Agent Workforce, Approvals and Activity modules are connected through same-origin server-side API routes. Workspace tokens remain in HTTP-only cookies and are forwarded by the server.

**Execution boundary:** agent records remain advisory-only. Registering or activating an agent does not start a worker or grant tools. Approved runs can be processed by the optional Ollama advisory worker, which returns structured written analysis and usage telemetry only. Each model operation now runs in a disposable, resource-limited child process that receives neither the worker credential nor the control-plane API URL. The worker has no shell, browser, integration tools or external side-effect capabilities.

Phase 5 adds the agent run control plane: idempotent run admission, approval-bound payload hashes, workspace-scoped worker credentials, lease ownership, heartbeats, retries, cancellation and run-event audit. Phase 6 adds the opt-in restricted advisory worker using the Ollama chat API, strict JSON outputs and a bounded result schema. Phase 7 moves each approved model operation into a short-lived process with a sanitized environment, Linux resource limits and process-group cleanup. The worker has no Docker socket or database-network attachment and only starts under the Compose worker profile.

## Implemented modules

| Area | Current delivery |
|---|---|
| Identity and tenant access | Users, organisations, workspaces, memberships, JWT sessions, Argon2, RBAC and PostgreSQL RLS |
| Command centre | Next.js authenticated shell, workspace selector, responsive executive UI |
| Objectives and tasks | Tenant-scoped API and interactive workspace module; role-guarded lifecycle transitions |
| Agent registry | Advisory-only registry; requested tools are metadata and tool grants remain empty |
| Governance | Append-only audit events and scoped audit query |
| Policies | Explicit workspace rules; missing/disabled rules deny requests |
| Approvals | Payload-digest-bound requests, role-authorised decisions, self-approval protection, expiry and 1–3 distinct approvers |
| Agent run control plane | Idempotent run admission, approval-gated queueing, scoped worker credentials, lease protocol, retry budget, deadlines and cancellation |
| Advisory execution | Opt-in worker container; each run uses a short-lived resource-limited child process, strict structured output and heartbeat/cancellation handling; no tools or external side effects |
| Runtime operations UI | Specialist task assignment, run requests, run-event monitoring, cancellation and owner-only worker credential lifecycle |
| Usage and quota governance | Append-only per-run provider/model/token/latency records plus atomic monthly workspace token reservations/settlement; not a USD billing ledger |
| Simulation control plane | Tenant-scoped scenarios and immutable versions, policy-bound approvals, idempotent run admission, PostgreSQL claim queue, lease fencing, cancellation, reconciliation and accepted-result records |
| Mesa execution | Separate Python 3.12 worker profile, Mesa 3.5.4, synthetic deterministic scenarios, bounded child process and result validation; no LLM or live data |

## Documentation

- [Approved architecture baseline](docs/architecture/PENTAGON_Architecture_Baseline.md)
- [Phase 1 local development guide](docs/engineering/PHASE_1_FOUNDATION.md)
- [Phase 2 command centre guide](docs/engineering/PHASE_2_COMMAND_CENTRE.md)
- [Phase 3 work and agent registry](docs/engineering/PHASE_3_WORK_AND_AGENTS.md)
- [Phase 4 policy and approvals](docs/engineering/PHASE_4_POLICY_AND_APPROVALS.md)
- [Phase 5 agent run control plane](docs/engineering/PHASE_5_AGENT_RUN_CONTROL.md)
- [Phase 6 advisory worker](docs/engineering/PHASE_6_ADVISORY_WORKER.md)
- [Phase 7 disposable per-run process isolation](docs/engineering/PHASE_7_DISPOSABLE_RUN_ISOLATION.md)
- [Phase 9 passkeys and MFA step-up](docs/engineering/PHASE_9_PASSKEYS_AND_MFA.md)
- [Phase 10 login abuse controls](docs/engineering/PHASE_10_LOGIN_ABUSE_CONTROLS.md)
- [Phase 11 account recovery and session management](docs/engineering/PHASE_11_ACCOUNT_RECOVERY_AND_SESSION_MANAGEMENT.md)
- [Phase 12 workspace token budgets](docs/engineering/PHASE_12_WORKSPACE_TOKEN_BUDGETS.md)
- [Production configuration and deployment gate](docs/engineering/PRODUCTION_CONFIGURATION.md)
- [Phase 8 refresh-token lifecycle](docs/engineering/PHASE_8_REFRESH_TOKENS.md)
- [Implementation audit](docs/engineering/IMPLEMENTATION_AUDIT.md)

## Universal agent orchestration

The universal federated orchestration architecture is an approved engineering target, not a claim that external agents are already connected or executable. The current control-plane worker remains advisory-only; remote execution must stay disabled until the identity, protocol, security and application conformance gates pass.

- [Universal Agent Orchestration Architecture](docs/architecture/UNIVERSAL_AGENT_ORCHESTRATION_ARCHITECTURE.md)
- [Universal Agent Interoperability Contract v1](docs/contracts/UNIVERSAL_AGENT_INTEROPERABILITY_CONTRACTS-v1.md)
- [Implementation and Deployment Plan](docs/implementation/UNIVERSAL_AGENT_ORCHESTRATION_IMPLEMENTATION_PLAN.md)
- [OpenCode Execution Prompt](docs/implementation/OPENCODE_UNIVERSAL_AGENT_ORCHESTRATION_EXECUTION_PROMPT.md)

## Foresight & Simulation

PENTAGON now includes a Mesa 3.5.4 runtime integrated with the platform identity, workspace policy, approval and worker-control foundations. The first release is restricted to built-in synthetic trade-corridor and fictional tax/investment scenarios. It is research-only, does not consume live CEEYU/ORBIT or EVA data, and does not make calibrated forecast or investment-suitability claims. The simulation worker remains opt-in and is not started by the default Compose profile.

- [ADR-0001 — Simulation and Foresight](docs/architecture/ADR-0001-simulation-and-foresight.md)
- [Reference Architecture](docs/architecture/SIMULATION-FORESIGHT-REFERENCE-ARCHITECTURE.md)
- [Engine Selection Assessment](docs/architecture/SIMULATION-ENGINE-SELECTION.md)
- [Isolated Mesa Simulation POC](simulation-poc/README.md)
- [Integration Contracts v1](docs/contracts/SIMULATION-FORESIGHT-INTEGRATION-CONTRACTS-v1.md)
- [Implementation Plan](docs/implementation/SIMULATION-FORESIGHT-IMPLEMENTATION-PLAN.md)
- [Durable Run Control Contract](docs/implementation/SIMULATION-DURABLE-RUN-CONTROL.md)
- [Simulation Repository Reconciliation](docs/engineering/SIMULATION_REPOSITORY_RECONCILIATION.md)
- [Simulation Runtime Integration and Operating Boundary](docs/engineering/SIMULATION_RUNTIME_INTEGRATION.md)

## Development

From the repository root, copy .env.example to .env, replace the local placeholders and run:

~~~bash
docker compose up --build -d
~~~

The command centre is served at http://127.0.0.1:3000. The FastAPI service is available locally at http://127.0.0.1:8000 for development. Neither the advisory worker nor the Mesa simulation worker starts by default. After creating an advisory worker credential and configuring its token/provider in a protected environment, start it with `docker compose --profile worker up --build -d worker`.

The Mesa simulation worker requires a separate simulation-only credential created in the active workspace by an appropriately authorised owner/admin. Store its one-time token in the protected `PENTAGON_SIMULATION_WORKER_TOKEN` environment variable (never in source control), then start it explicitly with `docker compose --profile simulation up --build -d simulation-worker`. A workspace must have an enabled `foresight.simulation.run` policy with `require_approval` effect. Runs remain synthetic-only; the worker has no direct database access or LLM credentials.

## Production configuration

Set ENVIRONMENT=production and supply separate unique values for PENTAGON_DB_PASSWORD, PENTAGON_APP_DB_PASSWORD and JWT_SECRET_KEY through the deployment secret source. Production startup rejects placeholders, loopback database endpoints, a non-pentagon_app API database role, missing or shared migration credentials, access-token lifetimes above 30 minutes, an insecure or mismatched WebAuthn RP/origin, and disabled MFA enforcement for sensitive actions. See Production Configuration.

The API and web services bind to loopback. Put a TLS-terminating reverse proxy in front of the command centre and keep the database and API private. Do not expose PostgreSQL or the FastAPI port directly to the internet.

## Security and release status

- Organisation and workspace authority is verified server-side from authenticated identity and active memberships.
- Client-provided scope identifiers are requests only, never proof of authority.
- Missing authentication, scope, policy or permission checks fail closed.
- Session tokens and secrets stay out of browser JavaScript and source control.
- PostgreSQL row-level security provides tenant isolation defence in depth.
- Audit records and approval decisions are append-only for the runtime application role.
- Model output, action payloads and agent tool arguments are untrusted input.
- Approval is not a command to execute: the worker revalidates authority for each run transition and returns advisory output only; no side-effecting tools are enabled.

**Not production-ready.** Per-session revocation, refresh-token rotation with replay-triggered revocation, passkey registration and server-verified MFA step-up for sensitive permissions are implemented. Account Settings includes one-time MFA recovery codes and active-session review/revocation. Remaining gates include password-reset and verified support recovery when both the account password and all recovery codes are lost; API-wide and source-network rate limiting beyond the account-keyed login throttle; OCI/VM-grade isolation for future arbitrary code or tool workloads; destination-level egress allowlisting; provider USD pricing, invoice reconciliation and failover; a managed secrets and TLS lifecycle; monitoring and alerting; encrypted backups and tested recovery; and independent security review/penetration testing.

## License

Proprietary — Roy AI Group.
