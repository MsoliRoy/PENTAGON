# PENTAGON Simulation Runtime Integration

- **Status:** First runtime integration slice; review and CI required
- **Engine:** Mesa 3.5.4
- **Python boundary:** Separate Python 3.12 package/container
- **Data boundary:** Synthetic-only scenarios; no external feeds or client records

## Runtime composition

The existing PENTAGON API remains the control plane. The advisory AgentRun queue and Ollama worker remain unchanged in purpose. The simulation path adds:

- `pentagon.foresight`: scenario, immutable version, run, event and accepted-result models.
- `pentagon.foresight.router`: tenant-scoped human and worker API routes.
- `pentagon.foresight.service`: canonical manifests, approval binding, event sequencing and result validation.
- `simulation-poc`: Mesa models, dedicated worker client and one-run child process.
- `0013_foresight_simulation`: PostgreSQL schema, worker-kind capability and RLS migration.

The root API dependency set remains Python >=3.11 and does not install Mesa. The worker package declares Python >=3.12 and pins Mesa 3.5.4. The worker calls the API and never connects directly to PostgreSQL.

## PostgreSQL queue decision for v1

The simulation run table is the durable queue. The worker claims approved rows with `SELECT ... FOR UPDATE SKIP LOCKED`, scoped to the credential's organisation/workspace. One database transaction persists the claim, lease generation, lease-token hash and sequenced event.

There is no external broker in this version, so there is no database/queue dual-write. This is an intentional v1 simplification from the broader durable-run-control specification. Do not add Redis or a message broker solely to dispatch this worker class. If dispatch later moves to an external broker or scheduler, introduce a transactional outbox and idempotent delivery first. PostgreSQL remains authoritative for run state.

## Human API surface

All routes are under `/api/v1/foresight`. Human routes require authenticated identity and active organisation/workspace membership.

| Method | Route | Permission / behaviour |
|---|---|---|
| POST | `/workers` | `foresight.worker.manage`; creates a one-time simulation-only token; recent MFA when configured |
| GET | `/workers` | Lists simulation worker credentials in active workspace |
| PATCH | `/workers/{credential_id}` | Activates/revokes only a simulation credential in active workspace |
| POST | `/scenarios` | `foresight.scenario.manage`; creates workspace scenario |
| GET | `/scenarios` | `foresight.run.read`; lists workspace scenarios |
| POST | `/scenarios/{scenario_id}/versions` | `foresight.scenario.manage`; publishes immutable built-in model version |
| GET | `/scenarios/{scenario_id}/versions` | `foresight.run.read`; lists versions |
| POST | `/runs` | `foresight.run.request`; creates approval-bound run and immutable manifest |
| GET | `/runs` | `foresight.run.read`; lists scoped runs |
| GET | `/runs/{run_id}` | `foresight.run.read`; reads lifecycle and manifest |
| GET | `/runs/{run_id}/events` | `foresight.run.read`; ordered event pagination |
| GET | `/runs/{run_id}/results` | `foresight.run.read`; returns only accepted result |
| POST | `/runs/{run_id}/cancel` | Requester or owner/admin; persists cancel intent |
| POST | `/runs/{run_id}/reconcile` | `foresight.run.reconcile`; privileged, evidence-backed recovery |

Worker-only routes are `/worker/claim` and `/worker/runs/{run_id}/{start,heartbeat,complete,fail,cancelled}`. They authenticate with `X-Pentagon-Worker-Token` and are scoped by the credential's tenant/workspace. The worker cannot select a tenant ID.

## Approval and policy

Run admission fails closed. The active workspace must have an enabled `foresight.simulation.run` policy with `require_approval` effect. The API binds an existing `ApprovalRequest` to the run, scenario version, seed, step count and manifest digest. The existing approval decision service advances the run from `awaiting_approval` to `queued` only after required approvals are satisfied.

The worker revalidates approval, policy, expiry, resource identity and payload digest before claim, start, heartbeat and result acceptance. A policy or approval revoked during execution moves the run toward cancellation.

Custom model parameters are disabled in this first runtime slice. Published versions select one of the two built-in synthetic models and retain an empty configuration object. Arbitrary user-provided code or model configuration is not accepted.

## Worker isolation

The optional Compose service is `simulation-worker` under the `simulation` profile. It uses `simulation-poc/Dockerfile` and is constrained to:

- Python 3.12, Mesa 3.5.4 and the worker HTTP client only;
- non-root image, read-only root filesystem and small writable `/tmp`;
- no-new-privileges, all Linux capabilities dropped, bounded PIDs, 512 MiB memory and one CPU;
- internal `worker_plane` network only, with API access but no database-network attachment or public egress;
- API token only in the worker parent process; child receives a minimal environment without control-plane credentials;
- one-run child process with CPU, file-size, open-file and core-dump resource limits, plus process-group cancellation.

These controls are a baseline for fixed trusted model code, not a hardened sandbox for arbitrary user-supplied code. A hardened OCI runtime, seccomp and AppArmor/SELinux policy or dedicated VM boundary remain required before executing untrusted workloads.

## Lifecycle and stale-worker fencing

A claim increments `lease_generation` and attempt count, stores only a hash of a random lease token, and binds the lease to the simulation credential and worker instance. Every worker mutation proves the credential, instance, token and generation. Old attempts are rejected after a new generation is issued.

Expired leases move to `reconciliation_required`, not blind retry. An operator must confirm the old process stopped and provide an evidence reference and reason before retry, failure or cancellation resolution. Result acceptance requires a current lease, active approval/policy, matching seed/steps/scenario type, Mesa 3.5.4, synthetic-data marker, bounded JSON envelope and expected history length.

Cancellation persists intent first. The worker acknowledges only after stopping the child. A claim/cancel race before model start is handled by checking cancellation before starting the child. Ambiguous outcomes remain unresolved until reconciliation.

## Initial scope and release gates

- Synthetic East African trade-corridor and fictional tax/investment allocation scenarios only.
- No Kenyan legal/tax rates, real investor portfolios, live assets or client records.
- No CEEYU or ORBIT evidence ingestion, EVA data or OXCART data integration.
- No LLM inference, tool calls, web browsing, trading or real-world side effects.
- No calibrated probability, causal certainty or forecast-accuracy claim.

Before production use, CI must evidence cross-tenant/RLS tests for all new tables and endpoints; idempotency and approval races; stale-generation write rejection; cancellation and process-crash handling; worker credential revocation; resource-limit and container inspection; backup/restore and retention; quotas/rate limits; monitoring; and independent security review. UI work follows API and governance stabilisation. Until these gates pass, the runtime is research-only.
