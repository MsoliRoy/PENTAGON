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

**Execution boundary:** agent records are advisory-only. Registering or activating an agent does not start a worker or grant tools. Approval records do not execute actions. A separately designed and tested runtime must enforce capability allowlists, exact approval payloads, expiry, resource isolation and budget limits before any side effect.

Phase 5 adds the agent run control plane: idempotent run admission, approval-bound payload hashes, workspace-scoped worker credentials, lease ownership, heartbeats, retries, cancellation and run-event audit. Phase 6 adds an opt-in restricted advisory worker using the Ollama chat API, strict JSON outputs and a bounded result schema. The worker has no shell, tools, Docker socket or integration permissions; it is isolated on a dedicated internal network and only starts under the Compose worker profile. It does not perform external side effects. The system is not yet a production release: per-run disposable isolation, tool permission architecture, provider budgets, secrets management, full operational hardening, restore drills and independent security review remain outstanding.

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
| Advisory execution | Opt-in worker container, Ollama provider adapter, strict structured output, heartbeat and cancellation handling; no tools or external side effects |
| Runtime operations UI | Specialist task assignment, run requests, run-event monitoring, cancellation and owner-only worker credential lifecycle |
| Advisory worker | Opt-in, restricted text-generation process using Ollama or an OpenAI-compatible provider; no tool calling, shell or external side effects |
| Usage telemetry | Append-only per-run provider/model/token/latency records; worker-reported data, not a cost or billing ledger |

## Documentation

- [Approved architecture baseline](docs/architecture/PENTAGON_Architecture_Baseline.md)
- [Phase 1 local development guide](docs/engineering/PHASE_1_FOUNDATION.md)
- [Phase 2 command centre guide](docs/engineering/PHASE_2_COMMAND_CENTRE.md)
- [Phase 3 work and agent registry](docs/engineering/PHASE_3_WORK_AND_AGENTS.md)
- [Phase 4 policy and approvals](docs/engineering/PHASE_4_POLICY_AND_APPROVALS.md)
- [Phase 5 agent run control plane](docs/engineering/PHASE_5_AGENT_RUN_CONTROL.md)
- [Phase 6 advisory worker and provider adapters](docs/engineering/PHASE_6_ADVISORY_WORKER.md)
- [Phase 6 advisory worker](docs/engineering/PHASE_6_ADVISORY_WORKER.md)
- [Implementation audit](docs/engineering/IMPLEMENTATION_AUDIT.md)

## Development

From the repository root, configure a local environment file and run:

~~~bash
docker compose up --build -d
~~~

The command centre is served at http://127.0.0.1:3000. The FastAPI service is available locally at http://127.0.0.1:8000 for development. The advisory worker is not started by default. After creating a worker credential in Agent Workforce and configuring its token/provider in a protected environment, start it with `docker compose -f compose.yaml -f compose.worker.yaml --profile worker up -d worker`.

## Security baseline

- Organisation and workspace authority is verified server-side from authenticated identity and active memberships.
- Client-provided scope identifiers are requests only, never proof of authority.
- Missing authentication, scope, policy or permission checks fail closed.
- Session tokens and secrets stay out of browser JavaScript and source control.
- PostgreSQL row-level security provides tenant isolation defence in depth.
- Audit records and approval decisions are append-only for the runtime application role.
- Model output, action payloads and agent tool arguments are untrusted input.
- Approval is not execution authorisation: the eventual runtime must revalidate policy and approval immediately before an action.

## License

Proprietary — Roy AI Group.
