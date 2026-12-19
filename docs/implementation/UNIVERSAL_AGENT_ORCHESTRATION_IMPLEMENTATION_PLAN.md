# PENTAGON — Universal Orchestration Implementation and Deployment Plan

**Status:** Approved programme baseline  
**Target:** Production-capable universal orchestration control plane  
**Execution approach:** Incremental, evidence-gated implementation  
**Deployment authorisation:** Not granted by this document  
**Repository baseline:** `release/1.0.0-rc.1`

## 1. Executive direction

PENTAGON must be made deployable as a secure control-plane foundation and then advanced to universal federated agent orchestration. These are related but separate acceptance decisions.

A successful build, passing CI run or running API is not a production approval. Likewise, a working PENTAGON release does not prove that BLACKBIRD, JOMO, EVA, OXCART or future application agents are integrated.

This programme therefore has two release tracks:

1. **Controlled control-plane deployment:** PENTAGON's identity, policy, mission/work management, registry, approval, audit and operational foundations are production-accepted. External agent dispatch remains disabled unless its individual gates pass.
2. **Universal orchestration release:** independently owned agents can be registered, qualified, discovered, authorised, dispatched, monitored and reconciled through the common A2A-based profile and federated authority model.

Do not label the first track "universal orchestration" before the second has passed its application conformance suite.

## 2. Current repository position

As checked on 19 December 2026:

- `main` remains at the earlier foundational baseline.
- `release/1.0.0-rc.1` is a separate candidate assembled from the more recent integration work.
- PR #25 is a draft release candidate PR and its manifest says HOLD / not approved for production.
- PRs #21–#24 remain open. The P0-hardening and connector increments require independent review; the release manifest also requires formal dependency integration.
- PR #16 is a separate draft coherent-platform integration programme and must be reconciled with the candidate; it is not a substitute for the release manifest.
- No review submissions were returned for PRs #16 and #21–#25 in the repository check.
- Candidate CI on commit `1c7e9d3499c56a8fe3e996e260ed271db4ccc8d2` passed (workflow run `50043889854`). This closes the candidate CI gate only.

Do not:
- Merge the release candidate or change `main` just because candidate CI passed.
- Mass-merge old or divergent feature branches.
- Merge the 94-commit `feat/integrations-first-production` branch wholesale; the existing integration programme records that it removes the Mesa runtime and conflicts with migration history.
- Provision live GitHub App/OXCART credentials or enable remote execution before the independent reviews and staging acceptance.
- Resolve migration conflicts by deleting or rewriting already accepted history.

## 3. Delivery workstreams

### Workstream A — release integrity and P0 hardening

**Objective:** establish one authoritative, reviewed release line.

Required work:
- Reconcile PRs #16 and #21–#24 against the exact RC tree. For every increment, record source branch, commit SHA, migration impact, dependencies, accepted tests and disposition.
- Use focused cherry-picks or selective file/commit porting. Do not mass-merge divergent branches or lose dependency ordering.
- Ensure the database bootstrap, `pentagon_app` runtime role and migrator separation are secure and reproducible on a clean database.
- Verify RLS is forced where required and runtime permissions cannot bypass tenant isolation.
- Complete an independent security/database review with review findings recorded and resolved.
- Ensure the candidate's final manifest references the exact merged source commits and fresh candidate-head CI.

**Exit criteria:** clean, reproducible migration/bootstrap; no unresolved P0 review findings; formal PR acceptance; exact candidate-head CI evidence; no migration history divergence.

### Workstream B — deployable control-plane operations

**Objective:** make the existing control plane operable under production conditions.

Required work:
- Production TLS termination, strict origin/host configuration and trusted-proxy policy.
- Managed secret delivery and documented rotation for DB, JWT, WebAuthn, connectors and workload identities.
- Platform-wide API and source-network rate limiting, abuse detection and alerting beyond the account-keyed login throttle.
- Service health, readiness and dependency health with structured logs, correlation IDs, metrics and traces.
- Off-host encrypted backups and a witnessed restore drill; documented RPO/RTO and recovery ownership.
- Database migration rehearsal, rollback/forward-fix policy and release compatibility checks.
- Resource limits, concurrency controls, graceful shutdown and worker drain/reconciliation.
- Production runbooks, incident ownership, security contact, emergency kill switches and feature flag inventory.
- Dependency and container-image pinning, provenance, SBOM/vulnerability scanning and secret scanning.
- Independent penetration testing and closure or formal risk acceptance for all findings.

**Exit criteria:** repeatable staging deployment; restore test passes; alarms reach an owner; security review complete; operational acceptance signed; no critical/high unresolved finding without a formally approved exception.

### Workstream C — agent interoperability standard

**Objective:** define one contract all independent application agents can implement.

Required work:
- Implement the approved Universal Agent Interoperability Contract v1 as versioned JSON Schemas and A2A 1.0.0 adapter contracts.
- Build conformance fixtures and compatibility tests for Agent Cards, input/output schemas, task lifecycle, artifacts, idempotency, events and cancellation.
- Use OpenAPI for product-owned business APIs and CloudEvents 1.0.2 for event envelopes.
- Use MCP only for explicitly granted tools/resources; it is not a substitute for A2A task delegation or source-system API contracts.
- Pin protocol and schema versions in the registry. Reject unknown major versions by default.

**Exit criteria:** a mock external agent can be registered, discovered and tested using the public contract without importing PENTAGON internals; contract tests pass from both sides.

### Workstream D — agent registry and discovery

**Objective:** change the advisory-only registry into a verified, governed catalogue of independent agents.

Required work:
- Add agent registration, agent-version, capability, evaluation, endpoint-binding and ownership models.
- Keep an immutable Agent Card digest and versioned PENTAGON registration record.
- Add verified lifecycle states: pending review, verified, enabled, suspended, revoked and retired.
- Scope discovery to the current PENTAGON workspace, purpose, data class, capability, autonomy, qualification and source mapping.
- Prevent self-registration from automatically enabling an agent.
- Add endpoint allowlisting, SSRF controls and safe health-check behaviour.
- Do not make the agent registry a second model/provider registry; GII/Roy AI remains authoritative for models.

**Exit criteria:** complete migration/RLS/RBAC tests; agent registration by an authenticated owning application; negative cross-workspace tests; agent card digest verification; owner approval; suspension/revocation effective immediately.

### Workstream E — federated workload identity and authority

**Objective:** permit cross-application delegation without a universal credential.

Required work:
- Define one service identity per product connector and agent workload, with issuer, audience, owner, expiry and revocation.
- Implement short-lived, audience-restricted delegated tokens. Prefer OIDC workload federation and OAuth token exchange (RFC 8693); add mTLS or DPoP where supported.
- Preserve human requester and acting workload as separate principals.
- Maintain explicit, auditable mappings between PENTAGON organisation/workspace IDs and product tenant/entity scopes.
- Calculate effective scopes as the intersection of human authority, workspace policy, agent capability, approval and source-product grant.
- Revalidate source-side authority on every consequential operation.
- Never pass human access tokens, database credentials or another application's secrets to an agent.

**Exit criteria:** positive and negative end-to-end tests across two independently authenticated staging applications; revoked/expired/wrong-audience tokens fail; cross-tenant access is impossible; original human and workload actors remain traceable.

### Workstream F — remote task orchestration runtime

**Objective:** dispatch and govern work performed in application-owned runtimes.

Required work:
- Add durable mission-to-task linkage, dispatch attempts, remote task identity, state transitions, policy snapshot, approval hash and result verification.
- Use transactional outbox for dispatch publication; do not introduce a broker unless measured requirements justify it.
- Implement idempotent submit/retry, bounded concurrency, deadlines, heartbeat or authenticated status polling, cancellation and reconciliation.
- Receive authenticated events or poll the A2A task endpoint; persist event IDs and deduplicate.
- Validate result schema, output bounds, provenance, acceptance criteria and side-effect receipts.
- Add compensation-required state for unknown outcomes after a possible source mutation.
- Retain audit events for every transition and operator override.

**Exit criteria:** dispatch, acceptance, status, cancellation, timeout, worker loss, duplicate event, retry, result verification and restart recovery tests pass against a remote mock agent and then an application-owned staging agent.

### Workstream G — application adapters

Integrate applications one at a time, in this order:

1. **OXCART:** engineering/operations metadata first; the existing read-only evidence client does not constitute an agent runtime. Publish a dedicated agent and task contract before write operations are considered.
2. **BLACKBIRD:** begin with research and evidence summarisation. Paper-trading or simulated outputs only; no direct order placement. Any future live action remains under BLACKBIRD's investment and pre-trade controls.
3. **JOMO:** reconcile its actual runtime/API contract, then start with read-only portfolio/risk evidence and controlled internal tasks.
4. **EVA:** reconcile the authoritative runtime/repository and household/legal-entity authorisation before connecting. Start with minimised, purpose-bound summaries; no broad wealth/client record replication.
5. **CEEYU / ORBIT / future products:** add only after their source authority, event provenance, data classification and conformance tests are agreed.

Each adapter requires: named owner, versioned contract, dedicated service identity, endpoint/origin allowlist, data purpose, source-side permission, staging credentials, positive and negative integration tests, audit trace, independent security review and rollback/suspension procedure.

No connector is considered live because environment variables are populated or a status endpoint says credentials are configured. A verified read/task must be completed and audited.

### Workstream H — General and Roy AI integration

**Objective:** make General the executive mission orchestrator without turning it into a parallel model gateway.

Required work:
- Implement mission decomposition and plan preview against registered agent capabilities.
- General AI Cabinet participants use independently qualified capability aliases and preserve initial positions, challenge, dissent, assurance and resolution versions.
- Migrate PENTAGON's direct Ollama advisory worker behind Roy AI Gateway.
- Obtain a PENTAGON-specific application identity and approved capability aliases from Roy AI Platform.
- Enforce task-family, data-class and consequence-level qualification before every inference.
- Preserve model/provider metadata, qualification snapshot, token/latency usage and correlation IDs.
- Fail explicitly when a capability is not qualified; do not silently substitute another model.

**Exit criteria:** no PENTAGON feature or worker calls a model provider directly; staging Gateway tests pass; browser code cannot call the application gateway credential; model policy cannot be bypassed by the agent; Cabinet audit/dissent and approval tests pass.

## 4. Required implementation sequence

| Sequence | Increment | Required output |
|---|---|---|
| 0 | Release and repository reconciliation | One coherent source branch; reviewed P0 and connector dependencies |
| 1 | Protocol contracts | JSON Schemas, A2A adapter contract, CloudEvents envelope, conformance fixtures |
| 2 | Registry and discovery | Database models, migrations, API, RBAC/RLS and admin workflow |
| 3 | Workload identity | Application/agent identity, token exchange/delegation, revocation and scope checks |
| 4 | Remote dispatch | Transactional outbox, A2A client, receipts, lifecycle, callbacks/polling, cancellation |
| 5 | First application adapter | OXCART or another application with an independently accepted staging runtime |
| 6 | General and Roy AI | Mission planning, Cabinet orchestration, Gateway-only inference |
| 7 | Remaining application adapters | BLACKBIRD, JOMO, EVA and subsequent systems |
| 8 | Production security and operations | Independent review, penetration test, backup/restore, telemetry, SLOs and runbooks |
| 9 | Production acceptance | Exact release commit, evidence manifest, go/no-go and rollback plan |

Do not start broad application onboarding before the protocol, identity and runtime gates exist.

## 5. Deployment gates

### Gate 1 — control-plane production candidate

Permits only PENTAGON's own user/workspace, objectives, governance, approvals, audit and operations capabilities.

Prerequisites:
- All mandatory RC blockers closed.
- P0 independent review passed.
- Production TLS, secrets, rate limits, monitoring, backups and recovery tested.
- No live external agent dispatch or consequential connector writes.
- All optional workers remain disabled unless their own gate has passed.
- Production deployment and rollback runbooks approved.

### Gate 2 — read-only ecosystem connections

Permits only explicitly scoped read-only data from applications with verified source contracts, source identities and audited staging acceptance.

Prerequisites:
- Per-connector security review.
- Source tenant/workspace mapping.
- Purpose and data classification.
- Freshness, provenance, error and outage handling.
- Cross-tenant denial tests.
- Live secret rotation and revocation tests.

### Gate 3 — bounded internal agent execution

Permits L2 work only for qualified agents with isolated runtimes, delegated scopes, budgets, task idempotency, deadline/cancellation enforcement and verified result receipts.

### Gate 4 — consequential operations

Permits only exact product-native commands after source-system approval, explicit human decision, payload-hash binding and independent domain controls. No universal, blanket or inferred permission.

A gate can be suspended without disabling the entire platform. Each agent, capability, connector and application must have an independent kill switch.

## 6. Production go/no-go checklist

A release owner must provide evidence for every item:

- [ ] Exact release commit and component dependency manifest are frozen.
- [ ] All required PRs are formally integrated in reviewed dependency order.
- [ ] Candidate-head CI passed on the exact release commit.
- [ ] Clean-database migration and restricted database-role bootstrap passed.
- [ ] Forced RLS, RBAC, tenant/workspace isolation and revocation tests passed.
- [ ] Independent security review and penetration testing completed.
- [ ] TLS, trusted proxy, CORS, rate limits and abuse protection verified.
- [ ] Managed secrets, rotation, revocation and no-secret logging verified.
- [ ] Observability, alerting, incident ownership and kill switches tested.
- [ ] Off-host encrypted backup and successful restore drill evidenced.
- [ ] Staging user journeys passed for allowed and denied roles.
- [ ] Connector tests passed only for explicitly enabled integrations.
- [ ] Worker isolation, outbound egress and budget enforcement passed before any execution is enabled.
- [ ] Operator/OpenCode permission-precedence tests passed.
- [ ] Rollback/forward-fix and recovery procedures rehearsed.
- [ ] Residual risks are assigned to named owners and formally accepted.

Any unclosed critical/high finding, unverified source identity, tenant-boundary defect, missing backup/restore evidence or untested production rollback blocks deployment.

## 7. Operating rule

The goal is not to make every agent run inside PENTAGON. The goal is to make every approved independent agent interoperable, discoverable, governable and auditable through PENTAGON while preserving each application’s own authority.

No implementation increment may claim completion based only on documentation, UI changes, a successful health check or a model-generated summary. Acceptance requires code, migrations, automated tests, integration evidence and operational proof.
