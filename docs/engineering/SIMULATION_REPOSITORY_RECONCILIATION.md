# PENTAGON Simulation Repository Reconciliation

- **Audit date:** 2026-12-14
- **Scope:** Connected GitHub repository branches and dependent pull-request stack
- **Status:** Remote GitHub inspection completed; no local developer working tree was mounted in this execution environment.

## Corrected repository finding

The default branch `main` is still a bootstrap README, but it is not the only implementation branch. The actual platform foundation exists on `feat/phase-1-foundation` and is proposed for integration by [PR #1](https://github.com/MsoliRoy/PENTAGON/pull/1). Therefore, the earlier main-only finding must not be interpreted as absence of platform code from the repository.

PR #1's foundation contains FastAPI, async SQLAlchemy/PostgreSQL, identity, server-derived organisation/workspace context, RLS, approvals, an agent-run control plane, scoped worker credentials, lease/heartbeat/deadline/retry/cancellation, an isolated advisory worker and workspace token-budget controls. Its PR description records successful CI run #300 with migrations, backend tests, frontend typecheck/build, Compose checks and health validation. PR #1 remains open and draft at the time of this audit; these features are not merged to `main`.

## Simulation stack

- [PR #7](https://github.com/MsoliRoy/PENTAGON/pull/7) contains the Mesa 3.5.4 architecture and isolated POC. It is retargeted to `feat/phase-1-foundation` so its documentation/POC is based on the actual foundation.
- [PR #8](https://github.com/MsoliRoy/PENTAGON/pull/8) adds the durable simulation run-control contract and is stacked on PR #7.
- The standalone Mesa POC has CI evidence, but it is not yet connected to PENTAGON's runtime control plane.

## Existing runtime reuse and gaps

The foundation already provides a generic advisory `AgentRun` queue and worker endpoints. Current semantics are coupled to approved workspace tasks, advisory agents, Ollama usage metadata and a worker that calls the Ollama provider in a disposable child process.

The simulation integration must therefore not simply route Mesa jobs through the current Ollama child process. It must preserve existing server-derived tenant scope, approval/policy validation, workspace-scoped credentials, lease expiry, heartbeat, cancellation and result acceptance controls, while adding a distinct deterministic simulation execution profile.

Key gaps to reconcile before runtime implementation:

1. **Worker capability isolation:** current worker credentials and claim operations do not distinguish worker execution classes. A Mesa worker must never claim an ordinary LLM advisory job, nor should the Ollama worker consume a simulation job.
2. **Run/result contract:** current completion requires model/provider/token usage metadata and records `ModelUsageEvent`. A deterministic simulation result should have a simulation-specific result schema and compute/resource usage, not fabricated LLM token usage.
3. **Lease fencing:** current `AgentRun` uses a random lease token, worker identity and expiry, but no monotonic lease generation. The simulation path must prevent a stale worker from writing after lease replacement.
4. **Runtime version boundary:** platform packaging supports Python >=3.11; Mesa 3.5.4 requires Python >=3.12. Keep Mesa out of the shared API dependency set and use a separate Python 3.12 worker image/package.
5. **Durable dispatch:** the current API claims jobs directly from PostgreSQL using row locks. A transactional outbox is not currently present. Do not describe one as implemented; either introduce it deliberately or document the database-claim queue as the current dispatch mechanism.
6. **Audit/event sequence:** existing run events are tenant-scoped and append-only by runtime grants, but do not yet expose a strict monotonic per-run sequence or provider event idempotency key.
7. **Cancellation semantics:** the current worker observes cancellation on heartbeat, but ambiguous process/provider termination and reconciliation need explicit simulation-worker handling.

## Engineering disposition

Do not introduce a duplicate identity system or let the Mesa worker write directly to the database. Extend PENTAGON's existing API and scoped worker protocol, or add a carefully isolated simulation-specific API sharing the existing identity/RLS foundations.

Keep CEEYU, ORBIT and OXCART evidence integrations read-only and governed. EVA data remains excluded. All inference remains behind Roy AI Gateway if/when a later simulation variant explicitly requires it. The current Mesa deterministic baseline makes no model calls.

## Local workspace limitation

The GitHub-connected inspection can establish remote branch and PR state only. No local PENTAGON checkout was mounted, so the local developer branch, uncommitted changes, ignored files and local divergence have not been inspected. Reconcile these on the developer host before local deployment or merge.
