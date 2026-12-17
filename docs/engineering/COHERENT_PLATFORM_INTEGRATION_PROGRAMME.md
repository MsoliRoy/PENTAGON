# PENTAGON — Coherent Platform Integration Programme

**Status:** Active integration control document  
**Integration branch:** `integration/coherent-platform-2026`  
**Baseline:** `main` at `57bd533996ad03aff6cda30d23cdbdcb8efdb862` at programme creation  
**Scope:** Reconcile all identified branches and open pull requests into one tested platform release candidate.

## 1. Objective and operating rules

PENTAGON will have one authoritative integration line. Feature branches are evidence and source material, not competing release lines.

Non-negotiable controls:

1. Do not force-push, delete, or mass-merge feature branches as a shortcut.
2. Do not merge a branch solely because it is ahead of `main`; inspect its complete diff, dependencies, tests, migrations and CI.
3. Preserve already-merged functionality on `main`. A candidate branch that deletes or regresses an accepted module is rejected until the deletion is proven intentional and separately approved.
4. Integrate by bounded capability increments. Resolve migration numbering and dependency conflicts before applying schema changes.
5. Every increment must pass backend tests, frontend typecheck/build, migration validation, container build/startup, health checks and security-specific regression tests.
6. No production activation, real client data, secrets, autonomous tool grants or consequential cross-system writes are authorised by this programme.
7. Keep `main` unchanged until the integration candidate has passed acceptance and a human-reviewed PR is ready.

## 2. Branch reconciliation snapshot

Comparisons below use GitHub compare API against `main`. “Ahead/behind” is commit topology, not a quality or mergeability verdict.

| Branch | Ahead | Behind | Initial disposition |
|---|---:|---:|---|
| `main` | — | — | Canonical baseline |
| `architecture/roy-ai-ecosystem-blueprint` | 8 | 12 | Reconcile docs + registry changes; diverged |
| `chore/roy-engineering-standard-v1` | 2 | 0 | Candidate for isolated engineering-policy integration |
| `docs/simulation-foresight-architecture` | 0 | 11 | Stale; no unique commits vs main |
| `feat/engineering-intelligence-v1` | 12 | 0 | Candidate feature; inspect API/UI and tests |
| `feat/integrations-first-production` | 94 | 0 | High-risk aggregate; do not merge wholesale |
| `feat/phase-1-foundation` | 0 | 12 | Superseded by main; no unique commits |
| `feat/simulation-durable-run-control` | 0 | 9 | Superseded by main; no unique commits |
| `feat/simulation-runtime` | 0 | 6 | Superseded by main; no unique commits |
| `feature/executive-desk-guided-intake` | 80 | 12 | Diverged integration stack; extract feature increment only |
| `feature/general-ai-cabinet` | 8 | 12 | Documentation/API contract candidate; diverged |
| `feature/general-intelligence-index` | 5 | 12 | Documentation contract candidate; diverged |
| `feature/simulation-durable-run-control` | 0 | 9 | Superseded by main; no unique commits |
| `fix/p0-production-hardening` | 4 | 0 | High-priority review candidate; inspect migration and runtime diff |
| `integration/github-app-readonly` | 34 | 12 | Diverged; extract read-only connector increment |
| `integration/oxcart-readonly-client` | 72 | 12 | Diverged; extract OXCART client and contract increment |
| `integration/oxcart-readonly-service-client-v1` | 3 | 0 | Candidate isolated client; compare against later implementation |
| `integration/phase-1-registry` | 7 | 12 | Diverged; registry capability is already present on main |

## 3. Material risks discovered

### 3.1 Aggregate branch regression risk

`feat/integrations-first-production` is 94 commits ahead of main, but its comparison includes removal of the Mesa simulation POC, simulation architecture documents, simulation models, routers, schemas, services and simulation tests. It also replaces the existing simulation migration with an integration-registry migration at revision `0013`.

This is a material regression and migration-history conflict against the current main baseline, which already contains the Mesa runtime and simulation control plane. Do not merge this branch wholesale.

### 3.2 Migration identity and ordering

The integration work has used `0013_integration_registry` while main already uses `0013_foresight_simulation`. The P0 hardening branch reports an integration registry migration at `0015`. Before integration, inspect the actual Alembic graph and every migration's upgrade/downgrade behaviour. Preserve a single linear or intentionally branched, validated migration history; do not renumber by assumption.

### 3.3 Duplicate integration implementations

GitHub contains multiple registry, GitHub and OXCART connector branches. In particular, the standalone OXCART service-client branch and the later combined OXCART read-only integration branch must be compared at file and contract level. Select one implementation based on security, scope enforcement, tests and current API compatibility.

### 3.4 Diverged histories

Several branches are 12 commits behind main and also contain unique commits. Their changes must be replayed or selectively ported onto this integration branch after review. Do not retarget and merge stacked PRs without verifying their actual merge base and diff.

## 4. Integration sequence

### Gate 0 — Baseline and inventory
- Freeze `main` as the canonical baseline.
- Capture branch/PR heads, commit comparisons, file changes and latest CI evidence.
- Confirm actual repository tree and migration graph.
- Maintain this register as each branch is dispositioned.

### Gate 1 — P0 production hardening
- Review `fix/p0-production-hardening` file-by-file.
- Prioritise executable-bit/bootstrap defect, DB-role grants, tenant/RLS/RBAC regression tests, API configuration, production Compose and deployment controls.
- Reconcile migration revisions against main before porting.
- Require clean CI and security review.

### Gate 2 — Engineering standards
- Port the shared engineering constitution, agent policies and OpenCode/Claude configuration from `chore/roy-engineering-standard-v1`.
- Validate JSON/JSONC, ensure no policy conflict, and ensure reviewer agents are read-only by default.

### Gate 3 — Group integration capabilities
- Reconcile the integration registry, GitHub evidence connector and OXCART read-only client.
- Choose one registry schema/API and one implementation per connector.
- Keep connectors server-side, tenant-bound, scope-minimised and read-only.
- Require explicit organisation/workspace-to-external-tenant mapping and managed secret references before activation.
- Do not claim live connection until staging acceptance with provisioned credentials.

### Gate 4 — Executive Desk and General
- Port guided intake without broadening authority beyond existing objective creation.
- Port General Intelligence Index contracts without creating a duplicate model registry or provider gateway.
- Implement Cabinet only after durable domain records, tenant RLS, legal state transitions, append-only evidence and concurrency/idempotency tests exist.
- Cabinet decisions remain advisory; consequential execution requires source-system approval.

### Gate 5 — Engineering Intelligence
- Integrate metrics API/UI and validate tenant scoping, aggregation correctness, empty states, permissions and cost attribution limitations.
- Do not represent token telemetry as USD spend or invoice reconciliation.

### Gate 6 — End-to-end release candidate
- Run full backend, database/RLS, frontend, accessibility/user-journey, security, Compose and deployment acceptance.
- Verify backups/restores, TLS, secret delivery, monitoring/alerts, rate limiting, incident response and recovery procedures.
- Complete independent security review and record residual risks.
- Open a single release-candidate PR to main only after all mandatory checks pass.

## 5. Acceptance gates per increment

An increment is accepted only when all applicable evidence is attached:

- Exact source branch and commit SHA recorded.
- Changed-file inventory and review of sensitive paths.
- No duplicate endpoint/model/schema or conflicting migration.
- Backend unit and integration tests pass.
- PostgreSQL tenant-isolation/RLS/RBAC tests pass.
- Frontend typecheck and production build pass.
- Container builds, Compose startup and readiness/health checks pass.
- Security tests cover authentication, authorisation, secrets, input validation and external-call boundaries.
- CI status is green on the exact candidate head.
- User-visible workflows are tested for permitted and denied roles.
- Documentation accurately distinguishes implemented, configured, connected and production-accepted states.

## 6. Current execution status

- Created `integration/coherent-platform-2026` from `main`.
- Completed compare-to-main inventory for all 17 non-main branches returned by GitHub.
- Identified branches that are stale/superseded, fast-forward candidates, and diverged stacks.
- Identified the aggregate branch's simulation deletion and migration conflict as a hard stop.
- No feature branch has been merged into this candidate yet.
- No CI result is claimed for this new branch; it currently inherits the main baseline plus this control document once committed.

## 7. Release rule

The programme is complete only when there is one tested, reviewable release candidate whose code, migrations, workflows and documentation agree. Branch count is not a delivery metric. Preserve source branches as historical evidence until their unique changes are either integrated, explicitly rejected, or marked superseded.


## Execution ledger — 17 December 2026

### P0 hardening candidate

- Pull request: https://github.com/MsoliRoy/PENTAGON/pull/17
- Head: `e77064bfaa7cd5fdc8c2de9f9c17ac83d65597a6`
- Status: ready for review; not merged.
- CI run: `50030766902` — **success**.
- Verified in CI: executable bootstrap script; pinned backend dependencies; restricted database role setup; Alembic upgrade; Ruff; backend tests; Mesa worker tests; development and production Compose validation; API, Mesa worker and web image builds; Compose startup; API readiness; command-centre health.
- Remaining gate: independent security/database review and explicit integration acceptance before merge.

### Engineering standards

- Pull request: https://github.com/MsoliRoy/PENTAGON/pull/19
- Branch: `integration/engineering-standards-2026`, created directly from this integration branch to avoid the stale/diverged history of the original source branch.
- Scope: 15 policy, agent and tool-configuration files; no runtime product code.
- CI run: `50032421094` — queued/in progress at the time of this ledger update.
- Remaining gate: CI completion plus runtime validation of OpenCode/Claude permission precedence and specialist read-only boundaries.

### Branch protection rules

- No feature branch is merged solely because its CI is green.
- Diverged source branches are not merged wholesale; changes are replayed onto this integration line in bounded increments.
- The aggregate integrations-first branch remains excluded because it removes already integrated Mesa simulation functionality and conflicts with the migration history.
- `main` remains unchanged by this integration programme.


### General / Cabinet specification package

- Pull request: https://github.com/MsoliRoy/PENTAGON/pull/20
- Scope: five documentation files covering Cabinet governance, the GII boundary, API/domain contract and implementation plans.
- CI run: `50033250099` — **success** (backend and frontend, including Compose/image/readiness acceptance).
- Status: ready for review; documentation only. No inference route, credentials or execution authority is activated.

### Engineering standards package

- Pull request: https://github.com/MsoliRoy/PENTAGON/pull/19
- CI run: `50032724699` — **success** (including JSON configuration validation, backend/Mesa tests, production Compose validation, image builds and live-stack health).
- Status: ready for review; runtime smoke tests in the installed OpenCode and Claude Code versions remain an operator acceptance item.
- The original stacked standards PRs #14 and #18 were closed as superseded. Their source branch remains available.

### Engineering Intelligence review

- Existing PR: https://github.com/MsoliRoy/PENTAGON/pull/15
- A metric-integrity defect was identified: usage events from failed runs could inflate a metric labelled successful-run telemetry coverage.
- The service now counts distinct succeeded runs with usage telemetry; failed-run usage remains in token totals but not the coverage numerator.
- Regression coverage was added. A stale downstream agent-token expectation caused the first CI run to fail; that assertion was corrected.
- Fresh CI run: `50033322989` — frontend passed; backend tests, lint, migration and Mesa tests passed; image build/stack acceptance was still running at the last check.
- PR remains draft until the fresh run completes and the feature is reconciled onto this integration line.

### Connector source selection — review decision

- Preferred OXCART implementation source: `integration/oxcart-readonly-client`. It has a request-scoped client, exact three-scope read-only token bundle, strict response schemas, bounded streaming responses, fixed origin validation, no redirects, disabled environment proxy inheritance, correlation IDs and one-workspace binding.
- Alternative `integration/oxcart-readonly-service-client-v1` is a smaller, competing implementation. Do not merge both; retain it only as reference until the chosen client is integrated and accepted.
- Preferred GitHub App implementation source: `integration/oxcart-readonly-client` stack, which also contains the GitHub App reader. Review found two hardening gaps: App private key appeared in dataclass repr, and upstream response bodies were not size-bounded. Both have been patched on that source branch with regression tests; CI run `50033614963` is in progress.
- The connector stack's old `0013_integration_registry` migration is rejected. The coherent migration chain keeps Mesa at `0013_foresight_simulation`, audit correlation at `0014_audit_correlation`, and the integration registry at `0015_integration_registry` from the P0 hardening candidate.
- Do not merge the 80-commit Executive Desk aggregate branch wholesale. Extract connector API/client increments and guided-intake UI separately after the authoritative registry and migration chain are integrated.


## 18. Consolidation ledger — 17 December 2026

### Integration line

The authoritative integration line is `integration/coherent-platform-2026`. `main` has not been changed by this programme.

| Increment | Pull request | Current position |
|---|---:|---|
| Engineering Intelligence | #15 | Merged into integration; corrected telemetry coverage and full CI passed |
| Engineering operating standards | #19 | Merged into integration; CI passed; local OpenCode/Claude runtime smoke test remains an operator acceptance item |
| General AI Cabinet + GII contracts | #20 | Merged into integration; documentation only |
| P0 hardening + metadata registry + Foresight | #21 | Ready for review; reconciled directly onto integration; CI run #504 passed end-to-end; independent security/database review remains required |
| Ecosystem architecture + Executive Desk blueprint | #22 | Ready for review; documentation-only stack on PR #21 |
| GitHub App + OXCART read-only evidence | #23 | Ready for review; reconciled CI run #561 passed end-to-end, including image builds and live-stack health; no live credentials provisioned |
| Executive Desk / My Desk guided intake | #24 | Ready for review; CI run #559 passed end-to-end, including image builds and live-stack health |

### Superseded pull requests

The following competing or stacked pull requests were closed after their unique material was preserved in the replacement increments:

| Closed PR | Superseded by | Reason |
|---:|---:|---|
| #2 | #21 and #22 | Legacy aggregate included a conflicting integration-registry migration; architecture/product docs were extracted |
| #4 and #5 | #23 | GitHub and OXCART clients ported onto the authoritative P0 registry and migration chain |
| #6 | #24 | Executive Desk intake extracted from the 80-commit aggregate branch |
| #12 and #13 | #20 | General Intelligence Index and Cabinet specs consolidated |
| #14 and #18 | #19 | Duplicate/stacked engineering-standard changes consolidated |
| #17 | #21 | Divergent P0 branch replaced by a single commit based directly on the coherent integration baseline |

### Branch disposition

- `feat/engineering-intelligence-v1`: implementation integrated through PR #15.
- `chore/roy-engineering-standard-v1`: policy/config integrated through PR #19.
- `feature/general-ai-cabinet` and `feature/general-intelligence-index`: documentation integrated through PR #20.
- `fix/p0-production-hardening`: source candidate retained for reference; reconciled implementation is PR #21.
- `architecture/roy-ai-ecosystem-blueprint`: documentation extracted into PR #22; old runtime/migration stack not retained.
- `integration/github-app-readonly` and `integration/oxcart-readonly-client`: source clients reviewed and ported into PR #23; their old registry/migration layer is not retained.
- `integration/oxcart-readonly-service-client-v1`: competing smaller client; superseded by the bounded client selected for PR #23.
- `feature/executive-desk-guided-intake`: UI increment extracted into PR #24; 80-commit aggregate not merged.
- `feat/integrations-first-production`: rejected for wholesale merge because it removes already integrated Mesa simulation components and collides with migration revision 0013.
- `feat/phase-1-foundation`, `feat/simulation-runtime`, `feat/simulation-durable-run-control`, `feature/simulation-durable-run-control`, `integration/phase-1-registry` and `docs/simulation-foresight-architecture`: stale/superseded or no unique implementation delta against the authoritative baseline; retain as historical references until final release cleanup.

No source branch has been deleted. Branch cleanup is deliberately deferred until replacement PRs are accepted and release evidence is complete.

### Current release gates

1. Independent security and database review of PR #21 before integration merge.
2. Complete CI and code review for PR #23; verify source-side GitHub App scopes, OXCART tenant mapping, secret injection and audited staging reads before enabling credentials.
3. Complete CI and review for PR #24; confirm objective creation remains the only side effect of guided intake.
4. Retarget and merge the stacked documentation and feature increments only after their parent integration is accepted.
5. Run full end-to-end acceptance, restore testing, infrastructure rate-limit/credential-stuffing controls, TLS/monitoring/secrets validation, isolated worker-runtime review and independent penetration testing before any production release.

The programme is an integration candidate, not a production certification. Passing CI is necessary evidence, not sufficient release approval.

### GitHub tenant binding update

The selected GitHub App connector is now bound to one explicit PENTAGON workspace through `PENTAGON_GITHUB_WORKSPACE_ID`, in addition to its repository allowlist. Provider status, pull-request and workflow-run reads reject every other workspace. A global repository allowlist is not treated as a tenant boundary. Multi-workspace GitHub access requires a separately reviewed workspace-to-repository mapping design.
