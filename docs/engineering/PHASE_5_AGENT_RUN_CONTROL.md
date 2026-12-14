# Phase 5 — Agent Run Control Plane

## Scope

Phase 5 adds durable run requests and a tenant-scoped worker lease protocol. It provides the API control plane and lease protocol. A separate opt-in text-only advisory worker and provider adapter are now delivered in Phase 6; this remains distinct from a general-purpose tool-using autonomous agent.

## Run admission

A user with `agent.run.request` may request a run only when:

- The task and agent belong to the active organisation/workspace.
- The task is assigned to that agent, is not completed/cancelled, and its objective is active.
- The agent is active, remains in `advisory` execution mode and has an empty `tool_grants` list.
- An enabled workspace policy exists for `agent.run.execute` and requires approval. Missing policy or an explicit deny blocks admission.
- The idempotency key is unique within the organisation/workspace. Replays with the same task, agent and input digest return the existing run; reuse with a different request returns a conflict.
- Input payloads are strict JSON, limited to 32 KiB and reject credential-like field names.

The run starts in `awaiting_approval`. A linked approval request binds the run, task, agent, input digest and empty tool-grant snapshot. Approval creates a queueable run; rejection, expiry or cancellation closes it. A high-risk policy still requires its configured number of distinct approvers.

## Command-centre operations

The Agent Workforce module now includes task assignment to active advisory specialists, run-request submission, run-status monitoring, run-event history and cancellation. The control panel reads the active workspace context and permissions before exposing controls. Worker credential creation, listing and revocation are owner-only. A token is revealed once and is not stored in browser storage. The screen makes clear that no executor is deployed.

## Worker credentials

- Credentials are created by a workspace owner and scoped to one organisation/workspace.
- A cryptographically random `ptw_` token is returned once. Only its SHA-256 hash is persisted.
- Token lookup uses a narrowly scoped PostgreSQL `SECURITY DEFINER` function with a fixed search path; no user-supplied tenant identifiers are trusted for worker scope.
- Revocation takes effect on the next worker API request.
- A worker credential cannot list data outside its own tenant scope.

## Lease lifecycle

The worker protocol exposes:

- `POST /api/v1/runtime/claim` — claim one approved queued run with a bounded 15–300 second lease.
- `POST /api/v1/runtime/runs/{id}/start` — verify lease ownership and re-check execution authority before moving to running.
- `POST /api/v1/runtime/runs/{id}/heartbeat` — renew a lease within the fixed run deadline and receive cancellation state.
- `POST /api/v1/runtime/runs/{id}/complete` — store a bounded JSON result after another authority check.
- `POST /api/v1/runtime/runs/{id}/fail` — record a sanitized error and apply bounded exponential retry where permitted.
- `POST /api/v1/runtime/runs/{id}/cancel` — cancel queued work immediately or signal an active worker for cooperative cancellation.

A lease token is returned only to the worker instance that claims the run. The database stores only its SHA-256 hash. Every subsequent worker operation is bound to the credential, instance ID, run ID, lease token and unexpired lease. Claim uses row locking with `SKIP LOCKED`; expired leases are reclaimed within the run's attempt budget.

## Revalidation at execution boundaries

Before claim, start, heartbeat and completion, the API revalidates:

- The linked approval is approved, unexpired and bound to the run.
- The approval payload exactly matches the stored run/task/agent/input hash and the empty tool-grant snapshot.
- The governing workspace policy is still enabled and still requires approval.
- The input digest remains intact.
- The agent remains active and advisory-only with no tool grants.
- The task remains assigned to that agent and non-terminal; the objective remains active.
- The run remains inside its hard deadline.

If a control fails, the run is cancelled or its claim is denied. Runtime execution records use a separate append-only run-event stream; they do not falsely attribute worker activity to a human user. The task is not automatically marked complete when a worker reports success.

## Runtime statuses

`awaiting_approval → queued → claimed → running → succeeded | failed | cancelled`

A retryable worker failure or expired lease may return a run to `queued`, subject to maximum attempts and the hard deadline. A user cancellation of running work sets a cancellation request; the worker is expected to stop at its next heartbeat and the API finalises cancellation.

## API surface

User-authorised:
- `POST /api/v1/runtime/workers`
- `GET /api/v1/runtime/workers`
- `PATCH /api/v1/runtime/workers/{credential_id}`
- `POST /api/v1/runtime/runs`
- `GET /api/v1/runtime/runs`
- `GET /api/v1/runtime/runs/{run_id}`
- `GET /api/v1/runtime/runs/{run_id}/events`
- `POST /api/v1/runtime/runs/{run_id}/cancel`

Worker-token-authorised:
- `POST /api/v1/runtime/claim`
- `POST /api/v1/runtime/runs/{run_id}/start`
- `POST /api/v1/runtime/runs/{run_id}/heartbeat`
- `POST /api/v1/runtime/runs/{run_id}/complete`
- `POST /api/v1/runtime/runs/{run_id}/fail`

## Explicit non-goals and release gates

Phase 5 itself supplies no worker polling service or model adapter. Phase 6 adds a long-lived, opt-in worker container for advisory model output only. It is not a disposable container per run and does not provide tool execution, shell access, secret injection, queue broker, output review workflow or production deployment. A run that reaches `succeeded` is a control-plane result record only; it must not be represented as proof that a real agent performed work unless a separately deployed worker implementation exists.

Before real execution is enabled, implement a sandboxed worker image, provider/model gateway, per-tool allowlists, scoped secret handoff, resource and cost budgets, cancellation enforcement, outbound network policy, operational monitoring and independent security review.
