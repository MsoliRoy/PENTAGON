# General AI Cabinet — Implementation Programme

**Status:** Approved programme baseline  
**Target repository:** `MsoliRoy/PENTAGON`  
**Dependency:** PENTAGON identity, policy, approval, audit and agent run control; Roy AI GII and Gateway contracts

## Executive outcome

Deliver a first-class Cabinet experience in PENTAGON where an executive can convene a specialist AI council, obtain independent analysis, challenge assumptions, review assurance findings, approve or reject a resolution and—only through existing policy-bound controls—admit bounded work.

The Cabinet is a governance and deliberation layer over existing platform foundations. It is not a new model gateway, model registry, approval engine or unrestricted agent runtime.

## Delivery sequence

### Tranche 1 — Domain and governance contract
- Approve the role catalogue, meeting state machine and decision boundary.
- Define typed domain resources and API contracts.
- Map every operation to workspace permissions and existing policy/approval mechanisms.
- Establish threat model, failure behaviour, audit and acceptance requirements.

**Exit:** governance and API contracts reviewed; no duplicate authority or provider path.

### Tranche 2 — Durable Cabinet control plane
- Add workspace-scoped persistence for meetings, participant snapshots, evidence references, positions, challenges, assurance findings, resolution versions and human decisions.
- Add migrations with RLS, indexes, tenant-aware uniqueness and append-only decision/position records.
- Implement legal state transitions, optimistic concurrency, idempotency and audit events.
- Add permission seeds and owner/admin governance controls.
- Reuse existing approval tables where an approval policy is required.

**Exit:** database and API tests prove tenant isolation, fail-closed policy, immutable records and legal transitions.

### Tranche 3 — Executive Cabinet experience
- Add Cabinet navigation and meeting list/detail workspace.
- Build meeting creation and scheduling, participant selection, evidence brief, deliberation timeline, resolution memorandum and decision panel.
- Show each AI participant's role, qualified capability status, limitations and evidence provenance.
- Clearly label AI recommendation, human decision and execution status as distinct objects.
- Provide honest empty, unavailable, partial and blocked states.

**Exit:** frontend typecheck/build and permission-aware UI tests; no UI affordance implies authority not granted by API.

### Tranche 4 — Roy AI / GII integration
- Add server-side PENTAGON client adapter to the Roy AI Gateway.
- Resolve role to an explicitly enabled capability alias; never accept provider/model selection from the browser.
- Require qualification for task family, data class, consequence and mode.
- Preserve request IDs, qualification snapshot, usage, uncertainty, abstention and dissent.
- Keep direct Ollama/provider access out of Cabinet production path.
- Start with synthetic/public-only pilot until application identity and capability allowlist are explicitly activated.

**Exit:** contract tests for no capability, invalid credential, data-class denial, quota, timeout, malformed output, schema mismatch and provider outage.

### Tranche 5 — Independent deliberation and assurance
- Dispatch independent first-pass positions against one frozen brief.
- Persist first-pass outputs before revealing peer positions.
- Run structured challenge and response rounds.
- Add Assurance review using source-system evidence and deterministic validation where possible.
- Require explicit treatment of material dissent and unresolved exceptions.

**Exit:** tests demonstrate no peer leakage before initial submission, no silent dissent suppression, no LLM-only proof of factual verification and no synthesis when hard gates fail.

### Tranche 6 — Human decision and bounded execution linkage
- Submit immutable, content-hashed resolution versions.
- Record approve/reject/defer decisions against exact resolution hash.
- Convert approved conditions into execution proposals with owner, scope, dependencies, budget, deadline, acceptance criteria and stop conditions.
- Admit eligible internal tasks only through existing policy, approval and agent run control.
- Revalidate approval, scope, agent state, policy, payload hash and expiry at execution boundaries.
- L3 actions remain explicitly human-authorised in their source system.

**Exit:** changed payload invalidates approval; replay is idempotent; revoked permission stops dispatch; Cabinet approval alone cannot run a worker.

### Tranche 7 — Operations, assurance and release
- Add capability health, qualification expiry, meeting latency, partial failure, model drift and policy-violation monitoring.
- Add emergency stop for Cabinet dispatch and capability aliases.
- Add exportable audit and meeting records subject to access/retention policy.
- Conduct adversarial testing, independent security review and staging acceptance.
- Enable only approved workspace/capability combinations.

**Exit:** all release gates pass; operator runbook, rollback and incident process approved.

## Permission matrix

| Permission | Owner | Admin | Member | Viewer |
|---|---:|---:|---:|---:|
| Read Cabinet meetings | Yes | Yes | Policy-scoped | Policy-scoped |
| Create/manage draft | Yes | Yes | If explicitly granted | No |
| Convene and request deliberation | Yes | Yes | If explicitly granted | No |
| Attach restricted evidence | Policy-gated | Policy-gated | No by default | No |
| Submit resolution | Yes | Yes | If explicitly granted | No |
| Decide resolution | Explicit policy | Explicit policy | No by default | No |
| Manage role catalogue/capability allowlist | Yes | Explicitly delegated | No | No |
| Propose bounded execution | Yes | Yes | If explicitly granted | No |
| Admit execution | Existing approval and run permissions only | Existing approval and run permissions only | No by default | No |
| Emergency suspend | Yes | Explicitly delegated | No | No |

Actual permission names and role mappings must be reconciled with the current RBAC implementation before migrations; this table is a target, not a claim that permissions already exist.

## Trust scorecard and operational gates

No single composite GII score authorises use. Qualification is task- and data-specific. Monitor:

- factual claim support and citation integrity;
- calculation reproducibility;
- calibration and abstention quality;
- false confidence and unsupported assertion rate;
- challenge effectiveness and false agreement;
- prompt-injection and instruction-boundary resistance;
- schema compliance and reliability;
- latency, cost and quota adherence;
- provider/model drift and qualification expiry;
- privacy, egress and policy violations.

Hard stop conditions include credential exposure, unauthorised data egress, tenant boundary failure, unauthorised tool request, corrupted decision digest, audit write failure, revoked qualification or failed security gate.

## Threat model priorities

1. Cross-tenant meeting/evidence disclosure.
2. Prompt injection through source documents or meeting participants.
3. Model/provider substitution or stale qualification.
4. Sycophancy, correlated model error and manufactured consensus.
5. Forged or elevated data classification.
6. Approval replay, payload substitution and time-of-check/time-of-use gaps.
7. Audit tampering or sensitive prompt leakage.
8. Denial of service through unbounded deliberation, token use or retries.
9. Privilege escalation through Cabinet role assignment or execution proposal.
10. Failure to stop work after capability or membership revocation.

## Required test suites

- Domain/state-machine unit tests.
- PostgreSQL integration tests for RLS, append-only records, unique constraints and concurrency.
- API auth/RBAC/policy/idempotency tests.
- Deliberation ordering and peer-isolation tests.
- Output-schema and untrusted-content tests.
- Roy AI contract, qualification, egress and failure tests.
- Frontend permission/empty/partial/blocked-state tests.
- End-to-end staging tests for decision hash, approval expiry, revocation and execution admission.
- Adversarial tests for false premise, sycophancy, prompt injection, fabricated citations and deliberate dissent suppression.

## Release controls

- Feature-flag Cabinet per workspace.
- Default inference mode synthetic/public-only until approved Roy AI capability is enabled.
- No confidential/restricted external inference by default.
- No L2 execution until the exact task is approved and existing worker safeguards are verified.
- No L3 execution by AI.
- Emergency stop must prevent new model dispatch and new execution admission without deleting historical records.
- Do not label a meeting, decision or work item successful unless the corresponding persisted state and source-system verification confirm it.

## Immediate next engineering increment

Implement Tranche 2 against the actual PENTAGON package layout: inspect existing SQLAlchemy models, Alembic conventions, workspace RLS helpers, RBAC permission seeding, audit service, policy/approval service and API router registration before adding migrations or runtime code. Reuse those foundations; do not create parallel infrastructure.

The current PR is the architecture/API baseline only. Runtime implementation and test execution must be reported separately and must not be inferred from documentation commits.
