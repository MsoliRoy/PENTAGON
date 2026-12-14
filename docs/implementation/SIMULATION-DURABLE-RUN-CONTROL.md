# Simulation Durable Run Control — Implementation Contract

- **Status:** Proposed implementation contract
- **Version:** 1.0
- **Date:** 2026-12-14
- **Depends on:** PENTAGON secure platform foundation; ADR-0001; Simulation & Foresight Integration Contracts v1
- **Scope:** PENTAGON-owned control plane for tenant-bound, asynchronous simulation runs

## 1. Purpose and implementation boundary

This specification defines the durable control plane required before the Mesa proof of concept becomes a PENTAGON-managed worker.

PENTAGON owns scenario registration, evidence references, authorisation, immutable run manifests, lifecycle state, budgets, audit, dispatch, cancellation, recovery and result acceptance. A simulation provider executes a bounded workload; it does not own PENTAGON identity, tenancy, approvals or the authoritative run state.

The current Mesa package under `simulation-poc/` remains an isolated research worker. This document does not claim that a PENTAGON API, database, queue or worker service has been implemented. The connected `main` branch currently contains only the bootstrap `README.md`; the architecture/POC branch contains the target design and standalone POC. Runtime implementation must be rebased onto the actual platform foundation when that foundation exists.

### Non-goals for this increment

- No direct integration with CEEYU, ORBIT, OXCART or EVA.
- No EVA client, family, entity or portfolio data.
- No model-provider credentials or direct model API access inside a worker.
- No autonomous real-world actions, trading or operational execution.
- No claim that simulation outputs are validated forecasts.
- No independent microservice or alternate identity/database stack.

## 2. Control-plane invariants

These are release-blocking invariants, not optional implementation preferences.

1. **Server-derived authority.** Organisation, workspace, principal, role and permissions are resolved from the authenticated PENTAGON session and active membership. Request-body scope IDs are selectors only and never establish authority.
2. **Tenant containment.** Every scenario, version, evidence snapshot, run, attempt, event, intervention, result and artifact reference is scoped to an organisation and workspace. Reads and writes enforce application authorisation and PostgreSQL row-level security.
3. **One authoritative lifecycle.** PostgreSQL is authoritative for run state, transition history, idempotency, leases, budgets and accepted result metadata. Redis may coordinate transient work but must never be the sole record of a run or job.
4. **Immutable execution identity.** A run binds to immutable scenario-version, provider/runtime version, seed, validated configuration, evidence snapshot manifest, intervention revision, policy version and budget.
5. **Fenced workers.** A worker may publish heartbeat, events, state or results only while holding the current lease generation and lease token. Expired or superseded workers cannot overwrite newer attempts.
6. **Idempotent command handling.** Client submission, dispatch, provider start, event ingestion, intervention and cancellation operations have stable idempotency keys. Repeated requests return the original outcome or a conflict if the request body differs.
7. **Append-only audit trail.** State transitions, approvals, interventions, lease changes, cancellation requests, result acceptance and administrative recovery are recorded as immutable audit events.
8. **Bounded execution.** A validated run has hard limits for wall-clock duration, CPU, memory, agent count, event volume, artifact volume, retry count and any future model/token usage.
9. **No silent resubmission.** An ambiguous provider start/cancel outcome enters reconciliation. It must not be blindly retried with a new provider operation identity.
10. **No live side effects.** The worker can mutate only isolated simulation state. All downstream real-world actions remain outside the worker and require PENTAGON's separate approval workflow.

## 3. Logical components

Keep this within the PENTAGON modular monolith initially, with an isolated execution worker:

- `foresight.scenarios`: scenario definitions and immutable versions.
- `foresight.evidence`: authorised source references and immutable evidence manifests.
- `foresight.runs`: run submission, validation, state transitions, idempotency and result acceptance.
- `foresight.dispatch`: transactional outbox, dispatcher and scheduling policy.
- `foresight.workers`: worker registration, leases, heartbeats, fencing and recovery.
- `foresight.events`: ordered append-only run event stream.
- `foresight.interventions`: simulation-only, versioned state changes.
- `foresight.budgets`: resource reservations, usage accounting and hard limits.
- `foresight.artifacts`: metadata and access control for immutable object-store content.
- `foresight.audit`: security and governance audit records.
- `foresight.providers`: provider-neutral adapter; Mesa is the first bounded provider.

The API process must not run Mesa models in request handlers. The API validates and persists a run; a dispatcher hands it to an isolated worker process/container.

## 4. Durable data model

Use UUID primary keys. The exact SQLAlchemy naming and migration convention must follow the PENTAGON platform foundation; do not add a competing database base, session manager or migration system.

| Table | Minimum fields and constraints |
|---|---|
| `simulation_scenarios` | `id`, `organisation_id`, `workspace_id`, `owner_subject_id`, title, purpose, status, created/updated timestamps. Composite tenant/workspace ownership is mandatory. |
| `simulation_scenario_versions` | `id`, scenario ID, monotonically increasing version, immutable specification JSON, canonical content hash, author, created timestamp. Unique `(scenario_id, version)`; published versions cannot be updated in place. |
| `simulation_evidence_snapshots` | `id`, tenant/workspace, source system, source record/version, source and retrieval timestamps, classification, provenance reference, immutable object key when needed, checksum and schema version. |
| `simulation_runs` | `id`, tenant/workspace, scenario/version IDs, requester subject, provider/runtime identity, state, state version, seed, immutable run manifest/hash, policy version, budget reservation, idempotency key, request hash, created/queued/started/ended timestamps. |
| `simulation_run_attempts` | `id`, run ID, attempt number, lease generation, worker identity, lease-token hash, status, lease expiry, heartbeat, provider operation ID, started/ended timestamps, failure classification. Unique `(run_id, attempt_number)`; generation increases monotonically. |
| `simulation_run_events` | `id`, run ID, tenant/workspace, attempt generation, per-run sequence, event type, schema version, payload, payload hash, provider event ID, occurred/recorded timestamps. Unique `(run_id, sequence)`; provider event identity is idempotent within an attempt. |
| `simulation_interventions` | `id`, run ID, tenant/workspace, revision, payload/hash, actor, approval reference, applied state version, created/applied timestamps. Intervention payload is immutable after submission. |
| `simulation_results` | `id`, run ID, accepted attempt generation, manifest/result hash, metrics/claims JSON, uncertainty/limitations, provider metadata, accepted timestamp, reviewer disposition. A run has at most one accepted result version; corrections create a new run or explicit superseding record. |
| `simulation_artifacts` | `id`, run ID, tenant/workspace, object key, checksum, media type, byte size, classification, retention class, created timestamp. Object access is authorised through PENTAGON. |
| `simulation_budget_reservations` | `id`, run ID, tenant/workspace, budget policy/version, maximum wall time, CPU/memory/agent/event/artifact limits and reserved quota. |
| `simulation_budget_usage` | `id`, run ID, attempt generation, measured resource, quantity/unit, measurement source, recorded timestamp. Append-only; aggregate usage is derived or transactionally maintained. |
| `simulation_outbox` | `id`, tenant/workspace, aggregate/run ID, event type, idempotency key, payload, created/available timestamps, delivery count, lock/claim metadata and delivered timestamp. |
| `simulation_audit_events` | `id`, tenant/workspace, run/scenario reference, actor/service identity, action, before/after state or hashes, reason, correlation ID, timestamp. Append-only. |

### Indexing and relational controls

- Index every tenant/workspace-scoped lookup with the tenant and workspace keys first where query patterns permit.
- Unique idempotency constraint: `(organisation_id, workspace_id, idempotency_key)` for run submissions. Persist a canonical request hash; the same key with a different hash returns HTTP 409.
- Use composite foreign keys or equivalent database constraints so a child row cannot reference a run/scenario belonging to another organisation or workspace.
- Use database checks for non-negative counters, allowed state values, lease generation and budget bounds.
- Restrict update/delete permissions on events, audit rows, published scenario versions and accepted result manifests.
- Enable and test RLS using the exact platform role and transaction-local tenant context. RLS is defence in depth, not a substitute for service-layer permission checks.
- Object storage is not a relational source of truth. Persist checksum, size, media type, classification, retention and tenant/workspace linkage before accepting an artifact reference.

## 5. Run state machine

Canonical states:

- Non-executable: `draft`, `validated`.
- Active: `queued`, `preparing`, `running`, `cancelling`, `reconciliation_required`.
- Terminal: `completed`, `completed_with_warnings`, `failed`, `cancelled`.

Allowed transitions:

| From | To | Authority / condition |
|---|---|---|
| `draft` | `validated` | Validation service; schema, authority, evidence, provider capability and budget checks pass. |
| `validated` | `queued` | Authorised submitter; manifest frozen, budget reserved, idempotency record and outbox event committed atomically. |
| `queued` | `preparing` | Dispatcher/worker claim; current lease generation created. |
| `preparing` | `running` | Current fenced worker confirms provider start and emits run-started event. |
| `queued`, `preparing`, `running` | `cancelling` | Authorised user or policy service; cancellation intent persisted before dispatching cancel. |
| `running` | `completed` | Current fenced worker returns valid result; result acceptance and terminal transition commit atomically. |
| `running` | `completed_with_warnings` | Current fenced worker returns valid partial result with explicit warning classification. |
| Active non-terminal state | `failed` | Trusted failure handler after retry policy or permanent failure; reason and diagnostics recorded. |
| `cancelling` | `cancelled` | Worker/provider confirms stop, or recovery process safely proves the execution is no longer running. |
| `preparing`, `running`, `cancelling` | `reconciliation_required` | Provider operation outcome is ambiguous or lease recovery cannot establish authoritative execution state. |

A reconciliation operator/service may resolve `reconciliation_required` only with a recorded evidence-backed resolution: resume/reattach the known attempt, safely re-queue with a new fenced generation after proving no prior execution remains, mark failed, or confirm cancelled. Every resolution requires actor, reason, evidence and audit entry.

Terminal states are immutable. A late result from an old worker is rejected even if its payload appears valid. Do not reopen a terminal run to accommodate retries; create a new attempt only through the explicitly governed active-run retry path, and create a new run for a changed scenario or manifest.

Every transition increments `state_version` and appends its transition/audit event in the same database transaction.

## 6. Submission and transactional dispatch

1. Authenticate the principal and resolve active organisation/workspace membership server-side.
2. Authorise scenario read/run permissions and verify that the scenario version is immutable and published.
3. Validate the evidence manifest, classification, provider capability, intervention plan and run configuration.
4. Reserve budgets and enforce tenant/workspace concurrency quotas.
5. Canonicalise the request and calculate a request hash.
6. In one PostgreSQL transaction: create the run in `queued`; persist the idempotency key and request hash; create the initial state/audit event; create a dispatch outbox item; commit the budget reservation.
7. A dispatcher claims outbox rows using database-safe concurrent claiming (for PostgreSQL, typically `FOR UPDATE SKIP LOCKED`) and publishes/starts work idempotently.
8. Mark an outbox record delivered only after the dispatch handoff is durably acknowledged. A crash between publish and acknowledgement must be safe to replay.
9. Worker start must be correlated with the stable run ID and attempt generation. Duplicate deliveries must not create duplicate active executions.

Do not implement a dual-write sequence in which a database row is committed and a queue message is sent separately without an outbox or equivalent durable handoff.

## 7. Worker leases, fencing and recovery

- Each claimed attempt receives a monotonically increasing `lease_generation` and a cryptographically random lease token. Persist only a token hash where the token is a bearer secret.
- Lease acquisition and renewal are conditional database updates. Renewal succeeds only where run ID, attempt ID, generation, token hash and non-terminal state all match and the lease has not been superseded.
- Every worker-originated write includes run ID, attempt ID, generation and lease proof. The service checks these values in the same transaction as the write.
- Heartbeats renew the lease and record progress. A missed heartbeat beyond the expiry/grace policy makes the attempt eligible for recovery; it does not itself prove the provider stopped.
- A recovery worker first reconciles provider status. It must not start a second execution while the previous execution may still be alive.
- A new attempt increments generation. Any old worker is fenced from event writes, state transitions, intervention application and result acceptance.
- Retry only classified transient failures, within attempt, wall-clock and budget limits. Schema failures, permission failures and invalid manifests are permanent.
- Worker shutdown is cooperative, but correctness must not depend on a graceful shutdown signal.

The implementation must have explicit tests for the stale-worker race: attempt N loses its lease, attempt N+1 is acquired, then attempt N tries to publish an event or result. Both writes must be rejected.

## 8. Cancellation semantics

Cancellation is a durable command, not a best-effort HTTP request.

1. Authorise cancellation against the current tenant/workspace and run permissions.
2. Idempotently record the cancellation request, actor, reason and correlation ID.
3. Transition the run to `cancelling` and write a cancellation outbox item in the same transaction.
4. Dispatcher delivers the cancellation to the exact current provider operation/attempt.
5. Worker stops accepting new simulation work, terminates the provider execution, flushes only already-valid events and confirms its final state.
6. The control plane transitions to `cancelled` after confirmation or evidence-backed recovery.
7. If provider status is ambiguous, retain `reconciliation_required`; never report success simply because the HTTP cancellation request was accepted.

Repeated cancellation returns the same durable cancellation outcome. A cancellation request racing with result completion is serialised by state-version/conditional-transition checks. Exactly one valid terminal outcome wins.

## 9. Events, interventions and result acceptance

### Event stream

- Run events are append-only and monotonically sequenced per run.
- Event envelopes carry schema version, run ID, tenant/workspace, attempt generation, provider/event identity, event type, timestamp and payload hash.
- Duplicate provider event IDs are idempotently ignored/acknowledged; conflicting payloads for the same identity raise an integrity error.
- Consumers use an opaque cursor/sequence and may reconnect without losing ordering.
- Event payload size and event rate are bounded. Large transcripts/graphs are artifacts referenced by checksum, not embedded unbounded event payloads.

### Interventions

- Intervention is only permitted for a run in an explicitly intervention-capable state and within provider capability.
- Payload, actor, approval, schema version and target state version are frozen before dispatch.
- The worker validates the exact intervention against domain rules and its current state version.
- An intervention applies only to the isolated simulation. It never invokes live integrations.
- Duplicate intervention submissions are idempotent; stale state-version interventions return conflict.

### Result acceptance

The control plane accepts a provider result only when:

- the run is non-terminal and in an allowed completion path;
- attempt generation and lease proof are current;
- result schema/provider version is supported;
- manifest hash, run ID, scenario version and evidence manifest match the submitted run;
- configured budgets and artifact constraints were not bypassed;
- claims include epistemic labels, uncertainty and limitations;
- referenced artifacts exist and their checksum, size and tenant/workspace match;
- result acceptance, accepted generation, final events, budget settlement and terminal state can be committed consistently.

A worker-produced JSON file alone is not an accepted PENTAGON result.

## 10. Resource and cost governance

Every run receives a policy-versioned reservation with hard maximums for:

- wall-clock duration and queue wait;
- CPU shares/time and memory;
- synthetic actors, model turns and event count;
- artifact count and total bytes;
- retries, concurrent attempts and intervention count;
- future gateway request/token/cost ceilings if LLM-assisted behaviour is approved.

Enforce limits at validation, dispatch and runtime. A post-hoc usage record is not a hard limit. On limit breach, stop the run, preserve diagnostics and mark a controlled warning/failure/cancellation state.

Worker isolation baseline:

- non-root runtime identity;
- read-only root filesystem and bounded writable temporary directory;
- CPU, memory, PID and wall-clock limits;
- no host mounts or Docker socket;
- no ambient secrets;
- network disabled by default;
- when model inference is later approved, egress only through the authenticated Roy AI Gateway route with audience, scope, tenant, classification and quota enforcement;
- no direct credentials for external model providers;
- image and Python dependencies pinned and scanned.

## 11. Proposed API surface

These are target routes, not claims of existing endpoints. Exact routing/version conventions must follow the platform API once implemented.

| Method | Route | Required behaviour |
|---|---|---|
| `POST` | `/api/v1/foresight/scenarios` | Create scenario within server-derived tenant/workspace. |
| `POST` | `/api/v1/foresight/scenarios/{scenario_id}/versions` | Create immutable version; publish only after validation. |
| `GET` | `/api/v1/foresight/scenarios/{scenario_id}` | Tenant-authorised scenario view. |
| `POST` | `/api/v1/foresight/runs` | Submit run with idempotency key; return run ID and accepted lifecycle state. |
| `GET` | `/api/v1/foresight/runs/{run_id}` | Return tenant-authorised state, progress and manifest summary. |
| `GET` | `/api/v1/foresight/runs/{run_id}/events` | Ordered event pagination/stream with opaque cursor. |
| `POST` | `/api/v1/foresight/runs/{run_id}/interventions` | Apply approved simulation-only intervention with expected state version. |
| `POST` | `/api/v1/foresight/runs/{run_id}/cancel` | Persist idempotent cancellation intent. |
| `GET` | `/api/v1/foresight/runs/{run_id}/results` | Return accepted result only; never expose unaccepted worker output as final. |

Use standard problem responses for unauthorised, forbidden, not found, conflict, quota exceeded and validation failure. Avoid revealing another tenant's object existence; cross-tenant IDs should resolve as not found.

## 12. Security, privacy and audit

- Require explicit permissions for scenario create/edit/publish, run submit/view/cancel/intervene, result review/export and reconciliation administration.
- Reconciliation is a privileged operator action with a reason code and evidence attachment; it is not a normal tenant user permission.
- Apply RLS to every tenant-owned table and test with the actual runtime DB role, including cross-tenant read/write attempts.
- Validate every provider event/result at trust boundaries; treat worker output and model text as untrusted.
- Preserve source provenance, classification and retention from evidence snapshots into run manifests and result references.
- Use signed or otherwise integrity-protected internal worker identity; do not trust a worker-supplied tenant ID.
- Audit access to results and downloadable artifacts, not only state changes.
- Exclude EVA data by default. Any later EVA scenario requires a separate purpose, minimisation, classification, privacy, retention and approval assessment.
- Do not store prompts, transcripts, evidence snapshots or model outputs beyond approved retention.

## 13. Observability and operational controls

Capture metrics with bounded-cardinality labels:

- queue depth, queue age, dispatch delay and outbox retry count;
- active runs/workers by provider and environment;
- lease acquisition, renewal, expiry and stale-write rejection counts;
- run duration, completion/failure/cancellation/reconciliation rates;
- retry count and failure classification;
- event lag, duplicate event rate and result acceptance rejection rate;
- reserved versus consumed budget and limit breaches;
- artifact bytes/count and retention/deletion outcomes.

Every log/trace/event must carry correlation ID, run ID, attempt ID/generation and tenant-safe pseudonymous context. Do not place secrets, raw sensitive evidence or full prompts in operational logs.

Provide operator views for stuck outbox entries, expired leases, reconciliation-required runs, quota exhaustion and failed artifact cleanup. Operator actions must be audited.

## 14. Required acceptance tests

### Identity and tenancy
- Unauthenticated requests cannot create, read, submit, cancel or intervene.
- User cannot select another tenant/workspace by changing request fields.
- Cross-tenant and cross-workspace lookups return not found and cannot mutate records.
- RLS blocks access using the actual runtime database role, not only a test/admin role.
- Membership revocation prevents new reads/writes and worker dispatch under revoked authority according to policy.

### Idempotency and transactional integrity
- Same run submission key + same canonical request returns the same run.
- Same key + different request hash returns conflict.
- Crash after DB commit but before dispatch is recovered from outbox.
- Crash after dispatch but before outbox acknowledgement does not create duplicate active executions.
- Budget reservation and run submission are atomic; failed submission leaves no orphan reservation.

### Worker leases and lifecycle
- Only legal state transitions succeed; state version detects races.
- Worker cannot publish after lease expiry or generation replacement.
- Old worker cannot overwrite events, interventions, budget or results after new generation starts.
- Heartbeat loss triggers reconciliation, not blind duplicate start.
- Crash/restart can recover queued and safely reattachable runs.
- Terminal state and accepted result are immutable.

### Cancellation and provider ambiguity
- Cancellation is idempotent and audited.
- Completion/cancellation race produces exactly one valid terminal outcome.
- Ambiguous provider start/cancel moves to reconciliation.
- Reconciliation resolution requires privilege, evidence, reason and audit.
- Cancellation is not reported complete until the execution is confirmed stopped.

### Events, artifacts and results
- Event sequence is strictly ordered and reconnectable.
- Duplicate provider events do not duplicate state changes.
- Conflicting duplicate event identity is rejected.
- Artifact checksum/tenant/size/classification mismatch blocks result acceptance.
- Invalid schema, stale generation or manifest mismatch blocks result acceptance.
- Result claims retain labels, source references, assumptions and uncertainty.

### Resource controls and operations
- CPU, memory, wall-time, actor, event, artifact and retry caps are enforced.
- Worker runs without network by default and cannot access host secrets or Docker socket.
- Operational metrics, audit records and stuck-run recovery are tested.
- Backup/restore preserves run lifecycle, event sequence, audit and artifact references.

## 15. Implementation sequence and release gates

Do not implement these tables/routes before the secure platform foundation is merged and the local working tree is reconciled with the connected GitHub repository.

| Order | Work package | Dependency / exit gate |
|---|---|---|
| 0 | Repository reconciliation | Identify the authoritative local branch, remote/head, uncommitted work and existing architecture; produce an implementation audit. |
| 1 | Platform foundation | FastAPI application, configuration/secrets, identity, verified organisation/workspace context, permissions, PostgreSQL, migrations, RLS, audit, health/readiness and CI. |
| 2 | Domain persistence | Scenario/version/evidence/run schema, tenant constraints, RLS tests and migration rollback/restore tests. |
| 3 | Lifecycle service | State machine, idempotent commands, transactional outbox, audit and budgets. |
| 4 | Worker control | Isolated worker, leases/fencing, heartbeats, event ingestion, cancellation, retry and reconciliation. |
| 5 | Mesa provider adapter | Implement the provider contract against the existing POC; provider start/status/events/cancel/results are idempotent and bounded. |
| 6 | End-to-end validation | Tenant attacks, crash/restart, stale worker, cancellation race, benchmark, backup/restore, privacy/security review. |
| 7 | Governed integrations | Only then consider read-only CEEYU/ORBIT evidence adapters; OXCART shared services through approved interfaces; EVA remains excluded pending separate approval. |

### Production gate

A production simulation run is not approved until all of the following are evidenced in CI and a controlled deployment:

- secure tenant-aware PENTAGON platform foundation;
- database constraints and RLS tests using the production-equivalent runtime role;
- outbox, idempotency, lease fencing, cancellation and reconciliation tests;
- resource and network isolation;
- backup/restore and retention verification;
- provider dependency, container and license review;
- reproducible run manifest and provenance;
- quantitative evaluation before any predictive/probability claim;
- human approval for any downstream consequential action.

Until then, the Mesa POC remains research-only and disconnected from live systems.
