# PENTAGON Simulation & Foresight — Implementation Plan

- **Status:** Proposed delivery plan
- **Date:** 2026-12-14
- **Scope:** Architecture-to-MVP delivery
- **Dependency:** ADR-0001 and the reference architecture

## Executive direction

Deliver a thin, secure, end-to-end simulation workflow before expanding agent populations or integrating sensitive data. Use the smallest useful runtime proof of concept, preserve provider optionality, and keep all work behind PENTAGON's identity, tenancy, orchestration and policy boundaries.

This plan is not a declaration that the connected PENTAGON repository already contains the required runtime. Repository reconnaissance and implementation must start from actual branch contents, not from architecture examples.

## Phase 0 — Architecture and repository reconciliation

**This PR delivers architecture documentation plus an isolated, non-production Mesa proof of concept. It does not integrate the worker into the PENTAGON API or connect live intelligence/business systems.**

Tasks:
- [x] Establish a separate review branch from main.
- [x] Record system ownership and integration boundaries.
- [x] Define the provider-neutral simulation architecture.
- [x] Define provisional API/event contracts.
- [x] Define licensing, privacy, evidence and validation gates.
- [x] Complete source-level engine selection; see SIMULATION-ENGINE-SELECTION.md.
- [x] Implement the isolated Mesa baseline POC and CI test workflow.
- [x] Pass the Python 3.12/3.13 test and restricted-container CI matrix.
- [x] Collect the initial synthetic scale-benchmark artifact.
- [ ] Review and accept ADR-0001.
- [ ] Reconcile these documents against the current local PENTAGON working tree and architecture decisions.
- [ ] Record any existing ADR numbering, package layout or migration conventions before implementation.

Exit criteria:
- Architecture owner accepts service boundaries and scope.
- Security/privacy owner accepts tenancy, data classification and sandbox controls.
- Legal reviewer assesses MiroFish AGPL-3.0 implications and dependency notices.
- No conflicts with current PENTAGON identity/orchestration foundation remain unresolved.

## Phase 1 — PENTAGON domain foundation

Build the PENTAGON control-plane domain before connecting any simulation provider.

Work:
1. Add scenario and immutable scenario-version models.
2. Add evidence-reference and snapshot metadata models.
3. Add simulation-run lifecycle and state-transition service.
4. Add tenant/workspace ownership, authorisation and database isolation.
5. Add idempotent run submission and durable queue registration.
6. Add append-only audit events and correlation identifiers.
7. Add budget, deadline, concurrency and cancellation policy.
8. Add minimal read APIs for scenario and run state.

Suggested module layout, to be reconciled with the repository:

    pentagon/
      foresight/
        scenarios/
        evidence/
        worlds/
        agents/
        runtime/
        interventions/
        analysis/
        evaluation/
        governance/

Acceptance:
- Cross-tenant and cross-workspace access tests pass, including guessed resource IDs.
- The server derives owner scope from verified identity/membership.
- Run state transitions are valid, durable, idempotent and audited.
- Duplicate queue delivery cannot duplicate a run or result.
- Cancellation, expired leases and ambiguous submissions cannot publish stale results.
- API process remains responsive during queued work.
- No provider credentials or sensitive payloads enter logs.

## Phase 2 — Mesa-first simulation proof of concept

The source-level engine assessment selected Mesa 3.5.4 as the preferred core ABM POC candidate. An isolated prototype now exists under `simulation-poc/`, with synthetic trade-corridor and tax/investment models, invariant tests, a non-root Docker image, CI tests for Python 3.12/3.13 and a scale-benchmark harness. The completed CI run passed 16 tests on each of Python 3.12 and 3.13, built the Docker image on both versions, and ran both scenario CLIs with no network, read-only filesystem, 512 MB memory and one CPU. The Python 3.12 job also completed the 10/100/500-agent scale benchmark and uploaded its JSON artifact. This is not production approval.

Work:
1. [x] Create an isolated Python 3.12+ Mesa 3.5.4 worker package under `simulation-poc/`; keep it outside the PENTAGON API runtime.
2. [x] Pin Mesa 3.5.4 in the POC package. Do not use Mesa 4 pre-releases.
3. [x] Implement two fully synthetic, bounded domain models: East African trade-corridor disruption and tax-policy/investment-allocation stress test.
4. [x] Define synthetic actor archetypes, state variables, transition functions, domain invariants, intervention types and result metrics. Keep all assumptions explicit and versioned.
5. [x] Implement a deterministic baseline with fixed seeds and no LLM calls.
6. [x] Add a bounded CLI (maximum 1,000 steps), isolated package boundary and JSON run manifest. [x] Add a non-root Docker image and CI smoke-test configuration with no network, read-only root filesystem, 512 MB memory and one CPU. [ ] Add durable PENTAGON job orchestration, cancellation, lease recovery, queue fencing and tenant-bound budgets in the next increment.
7. [x] Add and execute a scale-benchmark harness for 10, 100 and 500 synthetic trade actors. At 100 steps on a GitHub-hosted Python 3.12.16 runner, the model processed 1,000 / 10,000 / 50,000 agent-steps in approximately 0.0066 / 0.0303 / 0.1282 seconds, with tracemalloc peaks of approximately 46 / 69 / 190 KB. These are directional CI measurements, not total RSS or deployment capacity. [ ] Extend repeated-seed, CPU/RSS, cancellation and sustained-load analysis before production.
8. [ ] Only after CI and deterministic baseline tests pass, evaluate bounded LLM decision proposals through Roy AI Gateway.
9. [ ] Evaluate OASIS 0.2.6 only as an optional social-network/public-opinion submodel if that capability is required. Do not make it the core economic/geopolitical engine.
10. [x] Keep MiroFish as a product/workflow reference only; do not copy its source or add it as a dependency pending separate legal and security approval.

POC evaluation dimensions:
- Domain fit and ability to represent institutional/economic/spatial constraints.
- Reproducibility across fixed seeds and repeated runs.
- Correctness of domain invariants and independent calculation baselines.
- Data collection, batch runs and sensitivity analysis.
- Tenant isolation, runtime sandboxing and permission boundaries.
- Python compatibility, dependency footprint and SBOM.
- Worker startup, Python heap use, CPU/memory limits, throughput and cancellation.
- Gateway integration, token use and total cost for any LLM-assisted runs.
- Output provenance, limitations and evaluation readiness.

Initial execution profile:
- Small, bounded synthetic actor populations and time horizons.
- Public or synthetic inputs only.
- No EVA client data.
- No real-world write tools.
- No direct upstream database access.
- Hard caps on wall-clock time, model tokens, CPU/memory, provider spend and concurrent runs.

Acceptance:
- Mesa worker can prepare, run and complete the two synthetic scenarios under the PENTAGON worker contract.
- The same deterministic Mesa inputs and seeds reproduce the same output within the defined model/runtime contract.
- All state transitions satisfy explicit domain invariants.
- Event/result records are schema-validated, versioned and linked to the scenario and assumptions.
- Worker output is persisted idempotently and can be replayed/audited.
- Budget and resource caps are enforced.
- No source-system write credentials exist in the worker.
- LLM-assisted action proposals are structured, schema-validated and checked against domain constraints before changing simulated state.
- Quantitative outputs are compared with independent baselines; no probability claim is made without calibration evidence.
- Engine choice for production is recorded in a follow-up ADR after empirical POC results, security review and legal/dependency review.
## Phase 3 — Controlled intelligence-source integration

Start with read-only public/classified-at-approved-level evidence.

CEEYU:
- Implement against its actual published API/event contract once available.
- Preserve source ID, provider timestamp, collection timestamp, source state and provenance.
- Do not assume CEEYU signals are all verified events.

ORBIT:
- Consume only its governed, tenant-authorised observations and intelligence-event states.
- Retain AOI, acquisition/detection time, source observation IDs, algorithm/version, quality flags and validation state.
- Respect the distinction between candidate and confirmed event.
- Do not bypass ORBIT's approval lifecycle or query its database directly.

OXCART:
- Reuse approved platform identity/integration/audit capabilities via documented service interfaces.
- Include corporate/operational context only for approved use cases.

Acceptance:
- Each provider has a dedicated client identity, audience and minimum scopes.
- No provider integration is assumed active because a contract document exists.
- Source snapshot, checksum/version and classification survive into the simulation result.
- Provider outages degrade explicitly and never silently substitute invented data.

## Phase 4 — Outcome analysis and quantitative evaluation

Work:
- Separate qualitative emergent outcomes from statistical forecasts.
- Run multiple seeds/configurations and record the distribution of outcomes.
- Implement sensitivity analysis for assumptions and agent populations.
- Add historical replay only where a reliable time-indexed dataset exists.
- Compare to simple baselines and non-agent models.
- Evaluate calibration and proper scoring rules for probability outputs where appropriate.
- Track model drift and evaluation-set version changes.
- Record failure cases and counterexamples.

Acceptance:
- No numerical probability is displayed without a defined target, calibration set, validation period, sample size and uncertainty reporting.
- Agent consensus is never used as a direct probability estimate.
- Each result can be traced to the scenario version, assumptions, source snapshots, provider/model versions and event history.
- Evaluation can fail a simulation family or downgrade claims when validation is inadequate.

## Phase 5 — Governed OXCART/EVA use cases

OXCART:
- Allow approved corporate/operational scenarios through scoped data adapters.
- Ensure the runtime receives the minimum required projection, not unrestricted platform access.

EVA:
- Start only after a separate privacy, regulatory and data-governance assessment.
- Use purpose-bound, aggregated or de-identified exposures by default.
- Apply family-office, client and workspace isolation.
- Restrict model destinations based on data classification.
- Keep simulation outputs advisory; they do not trade, rebalance or alter client records.

Acceptance:
- Use-case owner, permitted fields, purpose, retention, model route and approval authority are recorded.
- Data minimisation and re-identification risk are assessed.
- Access is tested against family, entity and client boundaries.
- No simulation output can directly trigger a consequential EVA action.

## Phase 6 — Executive experience and operational release

UI capabilities:
- Scenario catalogue and version history.
- Source evidence and assumptions review.
- Agent population and configuration summary.
- Live run state, progress and resource use.
- Event timeline and intervention controls.
- Side-by-side scenario comparison.
- Evidence-linked result claims and uncertainty.
- Evaluation status, limitations and human review.
- Exportable report with source and run manifest.

Release gates:
- Authenticated, tenant-safe end-to-end tests.
- Security review and threat model.
- Prompt-injection and untrusted-source tests.
- Worker crash, lease, retry, cancellation and provider-outage tests.
- Capacity and cost benchmarks.
- Backup/restore and retention verification.
- Legal/licensing review.
- Quantitative validation for every forecast claim.
- Human approval and audit workflow for any downstream action proposal.

## Priority order

| Priority | Deliverable | Blocking dependency |
|---|---|---|
| P0 | ADR, architecture and contracts | Repository reconciliation |
| P1 | Tenant-safe scenario/run control plane | PENTAGON identity, workspace and database foundation |
| P2 | Provider POC and adapter | Durable job lifecycle and Roy AI Gateway contract |
| P3 | Public CEEYU/ORBIT evidence adapters | Provider API, scopes and event contracts |
| P4 | Quantitative evaluation | Versioned data and baseline datasets |
| P5 | OXCART/EVA use cases | Separate data/privacy approvals |
| P6 | Executive UI and production release | All preceding release gates |

## Explicit exclusions from the first MVP

- No production deployment on SV1; it remains a test/development host.
- No thousands-agent runs or unbounded concurrency.
- No autonomous financial, corporate, geopolitical or operational execution.
- No direct access to upstream databases.
- No use of identifiable client/family information.
- No claims of predictive accuracy before independent validation.
- No copying/forking of MiroFish into proprietary PENTAGON code before licensing review.

## Definition of MVP completion

An authorised user can create a versioned scenario using public or synthetic evidence, submit a bounded simulation, inspect its lifecycle and event stream, apply a simulation-only intervention, cancel or complete the run, and receive a result report whose claims are labelled, provenance-linked and reproducible within documented limits. Tenant isolation, resource limits, auditability and failure recovery must be demonstrated by automated tests.
