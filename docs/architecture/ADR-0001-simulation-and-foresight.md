# ADR-0001: PENTAGON Simulation and Foresight Capability

- **Status:** Proposed for review
- **Date:** 2026-12-14
- **Scope:** PENTAGON; integrations with CEEYU, ORBIT, OXCART, EVA and Roy AI Gateway
- **Supersedes:** None

## Context

Roy AI Group is developing a coordinated ecosystem:

- **PENTAGON** is the group-wide intelligence orchestration and execution-control platform.
- **CEEYU** observes, collects, contextualises and presents external-world intelligence.
- **ORBIT** produces evidence-linked geospatial and Earth-observation intelligence.
- **OXCART** provides shared platform and holding-company operating capabilities, including identity, security, APIs, observability and governed integrations.
- **EVA** owns wealth-management and family-office workflows and their sensitive client, family, entity and portfolio context.
- **Roy AI Gateway** provides model and inference capabilities through a controlled, provider-neutral interface.

The proposed capability is inspired by MiroFish's knowledge-graph construction, synthetic persona generation, multi-agent interaction, interventions and post-run analysis. It must not turn PENTAGON into another data-ingestion product, replace quantitative risk models, or acquire authority to act on live business systems.

The connected PENTAGON repository currently contains a bootstrap README. This ADR defines a target architecture; it is not evidence that the described runtime or integrations already exist.

## Decision

Establish a bounded **Foresight & Simulation** capability inside PENTAGON. It will provide scenario registration, evidence snapshotting, world construction, synthetic-agent orchestration, controlled interventions, result analysis and evaluation.

The capability is an internal PENTAGON domain/module with an isolated execution runtime. It is not a new peer application and is not a new source of truth for CEEYU, ORBIT, OXCART or EVA.

### Ownership boundaries

| Capability | System of responsibility |
|---|---|
| Executive objectives, plans, simulation lifecycle, permissions, approvals and audit | PENTAGON |
| External-world and open-source intelligence | CEEYU |
| Geospatial catalogue, observations, spatial processing and evidence provenance | ORBIT |
| Shared platform identity/security/integration and authorised holding-company operations | OXCART |
| Client, family, entity, portfolio and wealth-management records | EVA |
| Model inference, routing, capacity and usage metering | Roy AI Gateway |
| Hypothetical worlds, synthetic actors, interactions and interventions | PENTAGON simulation runtime |

No application may access another application's database directly. Cross-system exchange uses authenticated, versioned APIs or validated event contracts.

### Architectural shape

1. PENTAGON remains the control plane and owner of the simulation lifecycle.
2. The simulation runtime executes as an isolated worker/provider behind an internal adapter contract.
3. PostgreSQL remains the initial authoritative store for simulation metadata, lifecycle state, ownership, approvals, provenance references and audit links.
4. Object storage holds larger immutable source snapshots, transcripts, graph exports, reports and run artefacts.
5. Redis may coordinate transient queue state, scheduling and cache entries; it is not authoritative.
6. A dedicated graph database is not introduced for the first increment. Use relational representations and JSONB where sufficient; revisit graph infrastructure only after measured query and scale requirements.
7. All model calls go through Roy AI Gateway. Runtime workers do not hold independent provider credentials.
8. Long-running runs are asynchronous, budgeted, cancellable and observable.

### Engine selection outcome

The preferred core runtime for the first domain-specific proof of concept is **Project Mesa 3.5.4**, behind the PENTAGON provider contract. Mesa supplies general agent-based modelling primitives: custom agents/models, activation, spaces, events, data collection and batch runs. PENTAGON owns all domain semantics, actor archetypes, scenario state, evidence, governance, LLM policy, evaluation and reporting.

Use the Mesa 3.5.4 stable Mesa 3 line for the POC; do not select Mesa 4 pre-releases. Its package declares Apache-2.0 and Python >=3.12. The upstream documentation identifies Mesa 3 as the stable line, while the 3.5.4 package metadata still carries an Alpha development-status classifier. Treat this as a POC candidate and review maintenance/support status before production approval. Package and worker versions must be pinned and recorded.

**OASIS is optional, not the core engine.** Its Apache-2.0 social-platform simulation runtime may be evaluated as a bounded submodel for public-opinion, rumour or social-network diffusion. Its built-in platform actions are Twitter/Reddit-style interactions. A custom platform is possible, but a domain-specific economic or geopolitical environment would still need to be designed and validated. Review the dependency graph and artifact provenance before use.

**The complete MiroFish application is not selected.** Its AGPL-3.0 licence requires qualified legal review before any use that could create a proprietary integration or derivative work. The inspected implementation requires Zep Cloud graph memory, pins older OASIS/CAMEL versions than the current OASIS release, and the inspected Flask app factory has wildcard API CORS, body-level debug request logging and no visible authentication middleware. This is not a full security audit, but it makes direct adoption unsuitable without substantial legal, architectural and security work. Use MiroFish as a workflow reference only; do not copy its source into PENTAGON.

MiroFish and OASIS are not peer alternatives: MiroFish itself uses OASIS as its social-interaction execution layer. The detailed source-level assessment, synthetic POC scenarios and runtime-selection gates are recorded in SIMULATION-ENGINE-SELECTION.md. An isolated Mesa prototype is under simulation-poc/; it is not yet integrated into the PENTAGON API.

All engine integrations remain behind the provider-neutral contract. A provider change must not change PENTAGON scenario ownership, permissions, lifecycle, evidence provenance or result semantics.
## Evidence and epistemic controls

Every input and output must be typed and labelled. At minimum:

- **verified_observation**
- **source_report**
- **historical_fact**
- **unconfirmed_event**
- **scenario_assumption**
- **synthetic_actor_profile**
- **simulation_event**
- **simulated_outcome**
- **model_hypothesis**
- **human_assessment**

Every external evidence item retains source system, immutable source identifier, source timestamp, retrieval timestamp, version/checksum where available, classification, tenant scope and provenance link.

A simulation may consume only evidence and data explicitly authorised for its tenant, workspace, purpose and classification. Model-generated statements cannot be promoted to verified fact without independent validation and a human-governed workflow.

The runtime must not alter source observations or source intelligence. Simulation results are hypothetical and must be visibly labelled as such in all APIs, reports and UI surfaces.

## Identity, tenancy and privacy

- Resolve organisation, workspace, subject and permissions from the verified PENTAGON principal and active membership. Never trust a tenant or role asserted by a browser, agent or model.
- Every simulation, scenario version, source snapshot reference, agent, event, intervention, result and artefact is tenant/workspace scoped.
- Enforce application authorisation and database row-level security as defence in depth.
- Use dedicated service identities, audience-restricted tokens and least-privilege scopes for each provider integration.
- No cross-tenant retrieval, shared synthetic-agent memory or cross-workspace graph traversal is permitted by default.
- EVA data is excluded from the initial MVP. A later EVA use case must use explicit approval, minimisation and aggregation; identifiable client, family or account data must not enter external model contexts by default.
- Data classification controls whether a run may use a local model, an approved hosted model or no model at all.
- Retention and deletion policies must cover prompts, snapshots, embeddings, agent memory, transcripts, results and backups.

## Agent and intervention safety

Synthetic agents represent archetypes or explicitly authorised fictional roles, not covert replicas of identifiable real people. Personas are generated from permitted attributes, incentives and constraints. Sensitive personal attributes are not inferred.

Agents operate only inside the simulation sandbox. They receive no live write-capable integrations. Tool access, if any, is limited to explicitly registered simulation tools. Prompt text, retrieved material and agent-to-agent messages are untrusted inputs.

Interventions modify a versioned simulation state only. They do not call real-world execution tools. Any proposed real-world action is returned to PENTAGON as a recommendation and enters the existing policy and approval workflow. Approval must bind to the exact action payload, scope, expiry and policy version.

## Forecasting and evaluation

Agent consensus is not a probability estimate. The platform must distinguish qualitative emergent outcomes from quantitative forecasts.

Where numerical estimates are shown, the responsible quantitative method, calibration evidence, sample size, uncertainty interval, validation period and limitations must be recorded. Repeated runs, sensitivity analysis, historical replay and baseline comparisons are required before a simulation family may be described as predictive.

For LLM-based runs, capture model/provider version, prompt/template version, configuration, seed where supported, tool results, agent definitions and event sequence. Exact bit-for-bit reproducibility is not assumed where inference is stochastic; the system must support auditable replay and reproducibility envelopes.

## Consequences

### Positive
- Adds scenario rehearsal without duplicating intelligence collection.
- Keeps orchestration, data ownership and approvals aligned with PENTAGON's mandate.
- Allows the simulation provider to be replaced without changing application contracts.
- Supports future geopolitical, infrastructure, operational and wealth-risk use cases.
- Makes evidence provenance and uncertainty explicit.

### Costs and trade-offs
- Adds a resource-intensive worker capability and new abuse/observability surfaces.
- Requires data-sharing contracts and service identities across several systems.
- Requires a legal assessment before adopting AGPL-licensed components.
- Requires quantitative validation work; simulation output cannot be marketed as reliable forecasting before that gate is met.
- Introduces additional data retention, privacy and tenant-isolation obligations.

## Rejected alternatives

1. **Adopt the full MiroFish application:** rejected as the PENTAGON foundation because of its AGPL-3.0 licence review, Zep Cloud dependency, current API hardening concerns and social-platform-specific runtime composition.
2. **Use OASIS as the general domain simulator:** rejected as the core engine because its built-in action/environment model is social-platform-oriented; retain it as an optional social-diffusion component.
3. **Build every ABM primitive from scratch:** rejected for the first POC because Mesa provides established agent, scheduling, space, batch-run and data-collection primitives; PENTAGON still owns its own domain model and IP.
4. **Let CEEYU or ORBIT own simulation:** rejected because those platforms have distinct intelligence-provider responsibilities and should not own group-wide decision orchestration.
5. **Use LLM consensus as forecast probability:** rejected because social simulation outputs are not calibrated statistical estimates.
6. **Build a separate graph database immediately:** rejected until workload evidence demonstrates that PostgreSQL-backed representations are insufficient.

## Decision gates

This ADR records a preferred engine for a bounded proof of concept, not production engine approval. The source-level selection is documented in SIMULATION-ENGINE-SELECTION.md; no empirical runtime benchmark has yet been run. Implementation may proceed through the roadmap in the implementation plan, but production release requires:
- Security and privacy review.
- AGPL and dependency review.
- Tenant-isolation and service-identity tests.
- Evidence provenance and immutable-source tests.
- Worker budget, cancellation, crash recovery and idempotency tests.
- Provider-specific reliability and resource benchmarks.
- Quantitative validation for every numerical forecasting claim.
- Human approval for all consequential actions outside the sandbox.
