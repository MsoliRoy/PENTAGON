# GII Implementation Plan
## Delivery backlog, dependencies and acceptance

**Parent specification:** `docs/architecture/GENERAL_INTELLIGENCE_INDEX_SPEC.md`  
**Status:** Planned  
**Delivery approach:** incremental, test-gated, modular monolith

## 1. Repository discovery checklist

Before writing runtime code, inspect and record:
- active branch and merge base;
- FastAPI route/module conventions;
- SQLAlchemy model and Alembic migration head;
- tenant/RLS session helpers and RLS integration tests;
- provider gateway and Ollama adapter contracts;
- agent run admission, worker lease and result schemas;
- token reservation/settlement and usage telemetry;
- audit event and policy/approval APIs;
- frontend navigation, page and API proxy conventions;
- CI workflows and required PostgreSQL services.

Do not infer these contracts from README documentation alone.

## 2. Work packages

| ID | Work package | Dependencies | Acceptance evidence |
|---|---|---|---|
| GII-001 | Repository and threat-model reconciliation | None | Architecture delta, data-flow map, threat model |
| GII-002 | Domain contracts and task taxonomy | GII-001 | Typed schemas and contract tests |
| GII-003 | Model profile registry | GII-002 | CRUD, permission, secret-reference and RLS tests |
| GII-004 | Evaluation suite/case registry | GII-002 | Versioning, immutable case and access-control tests |
| GII-005 | Evaluation runner | GII-003, GII-004 | Repeatable runs, bounded execution, timeout and retry tests |
| GII-006 | Scoring and adjudication | GII-005 | Reproducible scoring, confidence and no-self-grading tests |
| GII-007 | Capability snapshots and eligibility gates | GII-006 | Threshold, quarantine and expiry tests |
| GII-008 | Specialist routing | GII-003, GII-007 | Explainable deterministic routing and no-eligible-model tests |
| GII-009 | Ensemble and adversarial review | GII-008 | Independent first-pass, dissent preservation and reviewer tests |
| GII-010 | Verification adapters | GII-009 | Evidence, citation, calculation and output-contract tests |
| GII-011 | GII API and audit integration | GII-003 through GII-010 | OpenAPI, RBAC, RLS and audit tests |
| GII-012 | Command-centre dashboard | GII-011 | UI, API proxy, accessibility and workspace-scope tests |
| GII-013 | Synthetic pilot and operations | GII-012 | Baseline comparison, SLOs, rollback and security sign-off |

## 3. Initial vertical slice

The first code increment should not attempt to build every benchmark or provider adapter. Deliver one end-to-end, low-risk vertical slice:

1. Register a model profile referencing an existing provider adapter and managed secret identifier.
2. Define a small, versioned synthetic reasoning/coding evaluation suite.
3. Run cases through the existing bounded advisory execution path.
4. Score objective checks outside the model under test.
5. Store immutable results and a capability snapshot.
6. Ask General's router for an explainable recommendation for the matching task family.
7. Record the route, selected profile, exclusions, policy version and rationale.
8. Expose read-only registry, evaluation and routing history in the API.

No arbitrary tools, external side effects, sensitive user data or autonomous provider activation are included.

## 4. Required test matrix

### Domain and persistence
- valid/invalid model profile and version;
- duplicate profile idempotency;
- suite and rubric version immutability;
- evaluation result immutability;
- workspace A cannot read or mutate workspace B records;
- RLS enforced with the production runtime role;
- migration upgrade and downgrade/restore strategy.

### Security and governance
- provider secrets never appear in API, logs, audit payloads or UI;
- unapproved provider is denied;
- unsupported data classification is denied before inference;
- profile registration does not grant tools or start a worker;
- policy denial fails closed;
- privileged mutations require the correct role and MFA step-up where required;
- critical incident quarantines a profile;
- evaluation artefacts respect retention and access policy.

### Evaluation quality
- objective scorer is independent from the evaluated model;
- malformed outputs fail the contract;
- repeated runs preserve run settings and provenance;
- confidence and sample size are displayed;
- model identity is blinded for human judgement review where feasible;
- scores are task-family specific;
- safety/reliability gates cannot be offset by aggregate score.

### Routing
- deterministic choice for identical inputs and policy version;
- ineligible profiles are excluded with explicit reasons;
- no eligible profile returns an escalation result;
- cost/latency never override hard safety or privacy constraints;
- ensemble first-pass prompts are independent;
- dissent and verifier evidence survive synthesis;
- provider timeout invokes only approved fallback profiles.

## 5. Release and rollback

- Feature flag GII disabled by default.
- Pilot only with synthetic or explicitly approved non-sensitive data.
- No schema change may bypass the existing Alembic chain or RLS test conventions.
- Provider-specific failures must not block the core command centre.
- On regression, disable GII routing and revert to the existing approved advisory path.
- Preserve immutable evaluation evidence for incident review.
- Do not label GII production-ready until independent security, privacy and operational acceptance.

## 6. Immediate next engineering action

Complete GII-001 against the actual implementation branch, then implement GII-002 and GII-003. The first code PR must include migration/RLS tests and use the existing provider gateway and worker contracts. Do not start a second gateway or execution worker.
