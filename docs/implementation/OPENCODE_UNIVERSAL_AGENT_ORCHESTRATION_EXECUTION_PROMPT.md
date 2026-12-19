# OpenCode Master Execution Prompt — PENTAGON Universal Agent Orchestration

You are the implementation team for the PENTAGON repository. Your mandate is to turn the approved architecture and interoperability contract into tested, deployable software. Do not confuse documentation completion with runtime delivery.

## 1. Mission

Implement PENTAGON as the universal, federated AI orchestration and governance control plane for independently developed agents across BLACKBIRD, JOMO, EVA, OXCART, CEEYU, ORBIT and future Roy AI Group applications.

Read these documents first and treat them as the governing requirements:
- `docs/architecture/UNIVERSAL_AGENT_ORCHESTRATION_ARCHITECTURE.md`
- `docs/contracts/UNIVERSAL_AGENT_INTEROPERABILITY_CONTRACTS-v1.md`
- `docs/implementation/UNIVERSAL_AGENT_ORCHESTRATION_IMPLEMENTATION_PLAN.md`
- `docs/architecture/PENTAGON_Architecture_Baseline.md`
- `docs/engineering/IMPLEMENTATION_AUDIT.md`
- `docs/releases/1.0.0-rc.1/RELEASE_CANDIDATE_MANIFEST.md`
- `docs/engineering/PRODUCTION_CONFIGURATION.md`
- `AGENTS.md`

The repository has multiple historical feature and integration branches. Do not assume every branch is safe to merge. Inspect the current branch, remotes, commit graph, migration head, CI workflows and open PR dependencies before changing code.

## 2. Non-negotiable boundaries

- Work in a new implementation branch created from the currently approved integration/RC base. Do not change `main`, rewrite release history, merge PRs, tag a release or deploy.
- Do not provision live credentials or enable live connectors. Use synthetic staging fixtures and mock transports.
- Do not expose or print `.env`, secrets, credentials, private keys, tokens, client data or database dumps.
- Do not add direct provider calls. All PENTAGON-initiated inference must use the Roy AI Gateway after its application identity and capability allowlist are verified.
- Do not grant agents shell, browser, arbitrary filesystem, unrestricted MCP tools or direct database access by default.
- Do not create a universal machine credential. Identity must be per application and per workload, short-lived, audience-bound and revocable.
- Do not assume PENTAGON workspace IDs equal BLACKBIRD/JOMO/EVA/OXCART tenant, household or legal-entity IDs.
- Do not weaken RLS, RBAC, approval, MFA, payload hashing, audit or source-system authorisation to make tests pass.
- Do not claim "production-ready", "verified", "connected", "deployed" or "universal" without the exact evidence required by the acceptance checklist.
- Do not run Docker locally. The developer environment is a Mac workstation where Docker has caused port conflicts. Use non-container local checks when available; rely on isolated GitHub Actions services for PostgreSQL/Compose integration validation. If a required dependency is absent, record it and let CI provide the authoritative run rather than installing or starting a host service without permission.

## 3. Operating mode

Use multiple specialist agents if available, with independent scopes and no conflicting writes:

1. **Repository/release architect:** branch and migration topology, PR disposition, exact baseline.
2. **Backend/runtime engineer:** registry, task model, dispatch and event lifecycle.
3. **Security engineer:** workload identity, policy enforcement, tenant mapping, secrets, SSRF, egress and sandbox boundary.
4. **Integration engineer:** A2A, OpenAPI and CloudEvents adapters plus mock application agents.
5. **QA/reliability engineer:** negative tests, contract tests, failure injection, idempotency, restart and recovery.
6. **Release engineer:** CI, images, production config, observability, backup/restore and release manifest.

The lead agent owns architecture consistency, task assignment and final acceptance. Agents must not independently alter shared migrations or the same files. Assign one owner for each migration sequence and coordinate changes through reviewed commits.

## 4. Phase execution

### Phase 0 — current-state and release reconciliation

Before coding:
- Inspect `git status`, current branch, remotes, recent commits and all relevant open PRs.
- Compare the exact RC candidate with the coherent integration line and current `main`.
- Inspect PRs #16 and #21–#25, their changed files, review state, CI evidence and dependencies.
- Inspect the Alembic migration graph and identify duplicate/conflicting revisions.
- Inspect the real current implementation of registry, runtime, audit, approvals, agent registry and connectors. Do not accept README statements as code evidence.
- Produce a concise inventory of delivered code, missing code, test gaps, migration risks and deployment blockers.
- Preserve the known regression hazard: do not merge `feat/integrations-first-production` wholesale because it removes the Mesa simulation runtime and conflicts with accepted migration history.
- If a required source branch or PR is stale, document its disposition rather than guessing.

Exit: a reviewed integration plan with exact SHAs and a conflict-free migration sequence.

### Phase 1 — interoperable agent contracts

- Add canonical JSON Schemas for registration, capability, task submission, acceptance receipt, result, status event and error envelope.
- Implement A2A 1.0.0 client/server integration using the standard Agent Card and task model; keep PENTAGON extensions namespaced.
- Implement version negotiation and explicit compatibility behaviour.
- Validate OpenAPI contracts for source-product APIs and CloudEvents 1.0.2 envelopes for asynchronous events.
- Keep MCP optional and tool grants empty unless separately approved.
- Add conformance fixtures that can be consumed by a mock independent agent written without PENTAGON imports.

Exit: schema validation, compatibility and contract tests pass.

### Phase 2 — registry and agent discovery

- Add agent, agent-version, capability, owning-application, endpoint-binding, evaluation snapshot and registration lifecycle models.
- Add Alembic migration(s) using the authoritative chain only. Do not create a competing revision or edit an already deployed migration.
- Enforce organisation/workspace RLS, server-derived context and least-privilege RBAC.
- Implement owner-authenticated registration, review, verification, enable, suspend and revoke.
- Pin Agent Card digest, card version, protocol version, schema digests and qualification expiry.
- Implement discovery by capability, task family, workspace, purpose, data class and autonomy.
- Add endpoint allowlisting, SSRF prevention, DNS/IP validation, redirect controls, bounded timeouts and response limits.

Exit: cross-tenant and unauthorised registration/discovery negative tests pass; no unverified agent can be dispatched.

### Phase 3 — workload identity and delegated authority

- Define distinct application and agent workload identities.
- Implement short-lived, audience-restricted delegated credentials with actor/subject separation and revocation.
- Use OIDC workload federation and OAuth token exchange (RFC 8693) where the source product supports it.
- Bind each token to approved product, environment, workspace mapping, capability and exact operation scopes.
- Revalidate authority at dispatch, remote acceptance, each sensitive operation and result receipt.
- Preserve source-side authorisation. Do not pass user bearer tokens to agent runtimes.
- Implement negative tests for wrong issuer/audience, expiry, revocation, replay, wrong workspace, missing scopes and stale policy.

Exit: cross-application staging identity tests pass with separate credentials and traceable actor chain.

### Phase 4 — durable remote orchestration

- Implement a transactional outbox and bounded dispatcher using the existing PostgreSQL control plane.
- Add idempotent task admission, remote task IDs, acceptance receipts, retries, deadlines, heartbeat/status reconciliation and cancellation.
- Map A2A remote task status into PENTAGON mission/task state without claiming a remote completion equals a verified outcome.
- Add event ingestion using CloudEvents; deduplicate, detect gaps and handle at-least-once delivery.
- Add result verification against JSON Schema, source provenance, payload digest, task acceptance criteria and source-system receipts.
- Add a compensation-required path for unknown outcomes after possible source mutation.
- Enforce server-side budgets, concurrency ceilings, rate limits and circuit breakers.

Exit: mock remote agent tests pass for success, duplicate submit, duplicate event, callback spoof, worker loss, cancellation, retry, timeout, malformed result and recovery.

### Phase 5 — first application adapters

- Start with a low-risk, read-only or internal-only application adapter, selected after confirming its actual service contract and owner.
- Do not treat the existing read-only GitHub/OXCART evidence connectors as agent-runtime adapters.
- Do not assume BLACKBIRD, JOMO or EVA already have compatible agent endpoints; inspect their repositories and implement source-owned contracts in separate PRs with their owners.
- EVA data is highly restricted: prove household/legal-entity authorisation and minimisation before any integration.
- BLACKBIRD trading remains paper/simulated only until separate investment, pre-trade and live-execution controls are approved.
- JOMO scopes must be reconciled against its actual runtime and domain authority.
- Every adapter must have a contract, test double, source-side scopes, staging verification, audit event and kill switch.

Exit: at least two independently implemented agent runtimes interoperate with PENTAGON through the versioned contract, without shared databases or credentials.

### Phase 6 — General and model gateway

- Implement mission plan preview and capability matching.
- Implement General AI Cabinet only with independently qualified roles and an Assurance stage.
- Preserve dissent and evidence provenance; do not treat model consensus as verification.
- Replace PENTAGON's direct Ollama worker route with a Roy AI Gateway adapter.
- Verify a PENTAGON-specific application identity, capability aliases, data-class policy and usage tracing before enabling inference.
- Do not add a second model registry inside PENTAGON or silently downgrade to an unqualified model.

Exit: automated proof that all PENTAGON inference passes through Roy AI Gateway, and that unsupported capabilities fail closed.

### Phase 7 — production hardening and release acceptance

- Complete independent P0 and connector security reviews.
- Complete independent penetration testing, dependency/image scanning and threat-model review.
- Verify TLS, proxy trust, CORS, API-wide/source-network rate limits, managed secrets, rotation and revocation.
- Verify logging, metrics, traces, alerting, dashboards and incident response.
- Perform off-host encrypted backup and witnessed restore test; record RPO/RTO.
- Verify migrations on a clean database, a production-like staging database and rollback/forward-fix procedures.
- Validate production Compose/deployment configuration, resource limits, worker drain, health checks and restart recovery.
- Complete user-journey tests for allowed and denied roles, approvals, connector failures, empty states and workspace switching.
- Complete operator permission-precedence tests for OpenCode/Claude.
- Update the release manifest with exact commit SHAs and evidence references.

Exit: every production checklist item has evidence and a named acceptance owner. Otherwise remain HOLD.

## 5. Test requirements

At minimum add:
- Unit tests for schemas, policy decisions, registry lifecycle and state transitions.
- PostgreSQL integration tests for migrations, forced RLS, RBAC and tenant isolation.
- Contract tests for A2A card, task acceptance, event and result schemas.
- Security tests for identity, audience, scope, delegation, revocation, SSRF and endpoint allowlist.
- Reliability tests for duplicate dispatch, duplicate event, retry, lost callback, restart, timeout and cancellation.
- Integration tests with independent mock agents and at least two application-owned staging agents.
- End-to-end tests that prove source-system authority is still enforced.
- CI that builds and tests the exact candidate commit.

A test that mocks out the policy, identity or RLS boundary is not evidence that the boundary works. Negative tests are mandatory.

## 6. Delivery discipline

- Keep changes incremental and reviewable. Do not generate a huge aggregate branch.
- Keep migrations additive and in the one authoritative chain.
- Run formatting, lint, type checks and the available local tests after each increment.
- Do not start local Docker services or occupy host ports.
- Use GitHub Actions for clean PostgreSQL and Compose integration runs.
- Record failures honestly. Do not delete tests, lower coverage, skip CI lanes or change test expectations merely to obtain green status.
- Create focused PRs with exact acceptance criteria and CI evidence.
- Do not merge PRs, create release tags, provision secrets, change production data or deploy.

## 7. Required final report

Report:
1. What was actually implemented (files, migrations, routes, UI).
2. Exact commits and PRs created.
3. Exact CI workflow IDs and job results.
4. Tests run locally and in CI, including skipped tests and why.
5. Security controls implemented and residual risks.
6. Applications genuinely connected versus merely designed.
7. Database migration and deployment evidence.
8. Production blockers and named owner/next evidence.
9. A release verdict: READY FOR STAGING, READY FOR CONTROL-PLANE PRODUCTION, READY FOR BOUNDED AGENT EXECUTION, or HOLD.

Never use one broad "production-ready" label to hide incomplete gates.
