# PENTAGON Foresight & Simulation — Reference Architecture

- **Status:** Target architecture; not yet implemented
- **Version:** 1.0
- **Date:** 2026-12-14
- **Related decision:** ADR-0001

## 1. Purpose

The Foresight & Simulation capability lets authorised PENTAGON users rehearse alternative futures using evidence-linked scenario models and interacting synthetic agents. It complements, not replaces, source intelligence, quantitative models or human decision-makers.

## 2. Logical architecture

    CEEYU ──────────────┐
      external signals  │
                        │
    ORBIT ──────────────┤     Governed integration gateway
      geospatial facts  ├──> Authentication • audience • scopes • quotas
                        │     provenance • classification • audit
    OXCART ─────────────┤
      platform/ops      │
                        │
    EVA ────────────────┘
      wealth context
                              |
                              v
                      Evidence/context registry
                      (authorised use only)
                              |
                              v
                      PENTAGON orchestration
                      objective • plan • policy
                              |
                              v
                      Foresight & Simulation
               ┌──────────────┼────────────────┐
               v              v                v
          Scenario       World builder    Agent factory
          registry       and graph        and personas
               └──────────────┼────────────────┘
                              v
                     Simulation provider
                    adapter / isolated workers
                              |
                     Roy AI Gateway (inference)
                              |
                   events • interventions • states
                              |
                 ┌────────────┴─────────────┐
                 v                          v
            Outcome analysis         Quantitative evaluator
                 └────────────┬─────────────┘
                              v
                     PENTAGON result review
                      audit • approval • report

## 3. Domain modules

The initial implementation should be a bounded PENTAGON module, not a collection of independently deployed microservices.

| Module | Responsibility |
|---|---|
| foresight.scenarios | Scenario definitions, versions, assumptions and ownership |
| foresight.evidence | Source references, immutable snapshots, provenance and classification |
| foresight.worlds | World state and relationship graph construction |
| foresight.agents | Synthetic actor archetypes, profiles, capabilities and lifecycle |
| foresight.runtime | Provider contract, run orchestration and worker integration |
| foresight.interventions | Versioned hypothetical changes to a run |
| foresight.analysis | Outcome synthesis, comparisons and causal/qualitative claims |
| foresight.evaluation | Historical replay, calibration, sensitivity, uncertainty and baselines |
| foresight.governance | Policy checks, approvals, budgets, retention and audit hooks |

Extract a separate deployment only when measured load, isolation or reliability justifies it. Keep the execution worker isolated from the PENTAGON API process from the first implementation.

## 4. Provider contract

The provider adapter should expose a narrow, versioned interface:

- **capabilities()** — provider name, version, supported agent features, intervention types, limits and known caveats.
- **prepare(run_spec, evidence_snapshot)** — validate and construct the isolated world.
- **start(run_id)** — begin asynchronous execution.
- **get_status(run_id)** — return provider state and progress.
- **stream_events(run_id, cursor)** — return ordered, typed run events.
- **apply_intervention(run_id, intervention)** — mutate only the isolated run state.
- **cancel(run_id, reason)** — request cancellation and confirm terminal state.
- **collect_results(run_id)** — return result references and provider metadata.
- **health()** — readiness and capacity, without exposing secrets.

Provider calls must be idempotent where possible. Provider uncertainty is represented explicitly; an ambiguous submission must enter reconciliation rather than being blindly resubmitted.

### Preferred proof-of-concept provider

Use **Mesa 3.5.4** as the preferred core ABM runtime for the first PENTAGON domain-model proof of concept, subject to the Python 3.12+ worker baseline and the release/maintenance review. PENTAGON owns its domain agents, world state, transition rules, evidence, evaluation and LLM policy; Mesa supplies modelling primitives only.

Keep **OASIS** as an optional provider for explicitly social-network-oriented submodels such as public-opinion and information diffusion. Do not use its Twitter/Reddit action model as the general economic or geopolitical environment.

Do not embed the complete **MiroFish** application or copy its source into PENTAGON at this stage. Its AGPL-3.0 obligations, Zep Cloud dependency and inspected API hardening gaps require separate legal/security review. Use it as a workflow reference only.

See [Simulation Engine Selection Assessment](SIMULATION-ENGINE-SELECTION.md) for the source-level comparison and the two synthetic POC scenarios. No empirical runtime benchmark has yet been completed.

## 5. Core entities

| Entity | Key fields / purpose |
|---|---|
| simulation_scenarios | Tenant/workspace, owner, title, purpose, status, scenario version |
| scenario_versions | Immutable assumptions, time horizon, actor archetypes, intervention plan |
| evidence_snapshots | Source system, source ID/version, timestamps, checksum, classification, immutable object reference |
| simulation_runs | Scenario version, provider/version, state, seed, run config, budget, started/ended timestamps |
| simulation_worlds | Run-bound world metadata and graph/artifact references |
| simulation_agents | Synthetic profile, archetype, permitted knowledge, behaviour config and version |
| simulation_events | Ordered events, actor references, event type, evidence/assumption labels |
| simulation_interventions | Run, exact intervention payload/hash, actor, authorisation and resulting state version |
| simulation_results | Outcome claims, metric references, uncertainty and supporting event/source IDs |
| simulation_evaluations | Baseline, replay set, metrics, calibration and reviewer disposition |
| simulation_artifacts | Object key, checksum, content type, retention and access scope |
| simulation_budget_usage | Token, model, agent-turn, compute, wall-clock and cost counters |

Use UUID identifiers and the existing PENTAGON migration conventions. Tenant/workspace ownership is server-derived. Add database constraints and row-level security where supported by the PENTAGON data-access model.

## 6. Run state machine

Allowed lifecycle:

    draft -> validated -> queued -> preparing -> running
                                      |         |
                                      v         v
                                  failed     completed
                                              |
    running -> cancelling -> cancelled       v
                                      completed_with_warnings

A run may also enter **reconciliation_required** when an external provider submission or cancellation has an ambiguous outcome. Terminal states are immutable; correction is recorded as a new event or run. State changes are committed by trusted PENTAGON application services, not directly by agents or model output.

Every transition has an idempotency key, correlation ID, actor/service identity, timestamp and audit event.

## 7. Integration contracts

### CEEYU

Initial access: read-only, public or appropriately classified external-world intelligence. Ingest signal/event IDs, source references, source and collection timestamps, confidence/status as published by CEEYU, and classification. Do not assume a CEEYU signal is a confirmed fact. Store a source snapshot or immutable reference according to the agreed retention contract.

### ORBIT

Initial access: read-only, governed intelligence event and observation references only. Preserve AOI, acquisition and detection time, source observation IDs, algorithm/version, validation state, quality flags and provenance. Do not reinterpret candidate events as confirmed detections. ORBIT's source database is never queried directly by PENTAGON.

### OXCART

Use shared platform identity, security, integration, audit and operational services through their documented interfaces. Operational/company data may be included only where a specific use case and access policy permit it. OXCART remains a separate application and data owner.

### EVA

Excluded from the first MVP. A later wealth-risk use case requires an approved purpose, tenant and family-office scope, data minimisation, aggregated or de-identified inputs by default, permitted model route, retention limits and explicit user authorisation. Never ingest all client/family/portfolio records as general simulation context.

### Roy AI Gateway

All LLM inference is routed through the gateway. Run requests include a workload class, data classification, cost ceiling, deadline, model capability requirement and correlation ID. The gateway decides provider/model placement under policy. No simulation worker may bypass routing or store provider API keys.

## 8. Evidence and result contract

Each result claim includes:
- claim_id, claim_type, statement and classification.
- status: hypothesis, simulated outcome, quantitatively evaluated, human reviewed, rejected.
- supporting_simulation_event_ids.
- source_evidence_refs and assumption_refs.
- method, provider, model and version metadata where relevant.
- uncertainty and validation metadata when numerical values are presented.
- limitations and created_at.

The UI and APIs must label results as simulated/hypothetical. Do not expose a single confidence score that conflates source reliability, agent consensus and statistical calibration.

## 9. Security controls

- Authenticated PENTAGON principal and verified organisation/workspace context.
- Dedicated OIDC client identity per upstream/downstream integration, with audience and minimum scopes.
- No client-supplied tenant override.
- Tenant and workspace checks at service and database boundaries.
- No write-capable tools to CEEYU, ORBIT, OXCART or EVA inside the simulation runtime.
- Runtime egress allowlist; deny arbitrary internet access by default.
- Prompt-injection-resistant ingestion pipeline; retrieved text is data, never policy.
- Secrets manager for provider and integration credentials.
- Rate, concurrency, token, agent-turn, wall-clock and monetary budgets.
- Append-only audit of creation, start, cancel, intervention, result release and approval.
- Redaction and retention controls for prompts, transcripts, memory and artefacts.
- Sandbox resource limits and worker lease fencing.

## 10. Observability

Capture per run:
- Queue wait, preparation, execution and analysis durations.
- Agent count, active turns, interactions and tool invocation counts.
- Provider/model versions, token use, cost estimates and budget exhaustion.
- Retry, timeout, cancellation and reconciliation counts.
- Worker health, lease expiry and resource pressure.
- Result quality and evaluation metrics.
- Human-review and approval latency.

Use the PENTAGON correlation ID across API, queue, worker, gateway and integration calls. Never place secrets, raw bearer tokens or unnecessary sensitive client data in logs.

## 11. Initial non-goals

- Autonomous real-world actions, transactions or portfolio rebalancing.
- Individual-level surveillance or covert digital replicas of identifiable people.
- Treating generated agent consensus as statistical probability.
- Real-time thousands-agent operation on the existing SV1 development server.
- Direct database coupling between applications.
- A new graph database before measured need.
- Unrestricted autonomous agents with broad tools.
