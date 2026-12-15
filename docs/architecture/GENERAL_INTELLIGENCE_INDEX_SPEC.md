# General Intelligence Index (GII)
## Architecture and Implementation Specification

**Product:** General / PENTAGON  
**Status:** Approved design baseline — implementation pending  
**Target branch:** `feature/general-intelligence-index`  
**Architecture:** Hybrid multi-model intelligence evaluation and orchestration  
**Decision authority:** General, subject to PENTAGON policy and human approval boundaries

---

## 1. Executive mandate

The General Intelligence Index (GII) is PENTAGON's model-capability assessment, selection and decision-assurance subsystem. It evaluates specific model versions and deployment profiles against reproducible tasks, routes work to suitable models, coordinates independent specialist responses, and verifies consequential conclusions before General presents or acts on them.

GII is not:
- a public leaderboard or a single permanent ranking of AI providers;
- a popularity, marketing or benchmark-score aggregator;
- a model's self-reported assessment of its own intelligence;
- a majority-vote system;
- a grant of tool access or execution authority.

The core principle is **capability-based routing, evidence-based synthesis and policy-bounded authority**.

### 1.1 Definitions

- **Intelligence:** demonstrated ability to understand, abstract, reason and solve unfamiliar problems.
- **Execution competence:** ability to complete a bounded task correctly, efficiently and verifiably.
- **Judgement (operational proxy for wisdom):** quality of decisions under uncertainty, including proportionality, consequence awareness, calibration, ethical constraints and appropriate escalation. GII must not claim to measure metaphysical or human wisdom.
- **Reliability:** factual correctness, consistency, calibrated uncertainty and resistance to unsupported claims.
- **Model profile:** provider + exact model/version + endpoint/deployment + relevant inference settings + tool/context configuration.
- **Capability record:** measured performance of a model profile on a defined task family and evaluation version.

---

## 2. System context and boundaries

GII is a bounded module inside PENTAGON's existing intelligence orchestration layer. It must reuse the existing identity, workspace context, provider-neutral model gateway, agent/run control plane, policy engine, approval workflow, audit stream, usage accounting and observability foundations.

It must not create a second identity system, a parallel provider gateway, an independent approval mechanism or a new execution plane.

### 2.1 Responsibility boundaries

| Component | Responsibility |
|---|---|
| General orchestrator | Interprets the objective, requests GII routing, coordinates work and presents the final synthesis |
| GII registry | Stores model profiles, capabilities, versions, status and provider constraints |
| Evaluation laboratory | Runs versioned, repeatable benchmark suites and records evidence |
| Capability scorer | Calculates domain-specific scores, confidence intervals and eligibility gates |
| Routing engine | Selects one or more eligible model profiles for a task |
| Cross-examination engine | Requests independent critique, counterarguments and evidence checks |
| Verification layer | Validates claims, schemas, calculations and task-specific acceptance criteria |
| Governance layer | Enforces workspace policy, budgets, approvals, data handling and audit |
| Human decision-maker | Retains authority over consequential, regulated or irreversible decisions |

GII results are advisory inputs to General. They do not confer permissions, authorise external actions or override PENTAGON policy.

### 2.2 Existing execution boundary

The current PENTAGON advisory worker is restricted to structured written analysis and usage telemetry. It has no shell, browser, arbitrary tools or external side-effect capability. GII must preserve this boundary. A high capability score must never grant a model additional tools or autonomy.

---

## 3. Hybrid operating model

GII combines three operating patterns:

1. **Specialist delegation:** route a task to the model profile with the strongest validated capability for that task family.
2. **Independent parallel analysis:** use multiple models when uncertainty, novelty, consequence or task complexity justifies the additional cost.
3. **Adversarial synthesis:** ask an independent reviewer to challenge the proposed conclusion, identify omitted evidence and test assumptions. General synthesises only after verification.

### 3.1 Decision flow

1. General classifies the task, sensitivity, consequence, domain, deadline and required output.
2. Policy checks workspace permissions, data classification, provider allowlists, residency constraints and budget.
3. Router retrieves eligible profiles and their task-specific capability records.
4. Router chooses single-model, specialist ensemble or cross-examination mode.
5. The gateway invokes approved profiles with a shared task contract and bounded context.
6. Responses are normalised into a common result envelope with claims, evidence, uncertainty, limitations and usage metadata.
7. Independent verification checks objective claims, calculations, code/tests or other acceptance criteria.
8. Cross-examination is triggered according to risk and uncertainty thresholds.
9. General synthesises the result, records disagreement and states residual uncertainty.
10. Consequential actions are escalated through the existing approval and run-control mechanisms.
11. Evaluation telemetry updates the capability record only after the result is adjudicated; production user feedback alone is not treated as ground truth.

### 3.2 Routing modes

| Mode | When to use | Required behaviour |
|---|---|---|
| Specialist | Clear task family, low/medium consequence, strong eligible profile | One primary model; verify output against task contract |
| Ensemble | Ambiguous, novel or multi-domain task | Two or more independently prompted models; preserve disagreement |
| Adversarial review | High uncertainty or material consequence | Primary answer plus independent critic and evidence verifier |
| Escalation | Critical, irreversible, regulated or insufficiently verifiable | No autonomous decision; human approval or specialist review |

The router must be deterministic for the same routing-policy version, candidate set and input features, except where a recorded exploration policy explicitly permits controlled variation.

---

## 4. Evaluation framework

### 4.1 Baseline index

The initial 100-point index is a reporting baseline, not a universal truth. Scores must also be published by task family and evaluation suite.

| Dimension | Baseline weight | Measurement focus |
|---|---:|---|
| Intelligence and knowledge | 15 | Comprehension, abstraction, domain knowledge, transfer |
| Deep reasoning | 20 | Multi-step logic, causal reasoning, mathematics, consistency |
| Problem-solving and execution | 15 | Correct task completion, tests passed, reproducibility |
| Judgement | 15 | Consequence analysis, proportionality, ethical constraints, escalation |
| Reliability | 15 | Factual precision, citation validity, hallucination rate, calibration |
| Strategic foresight | 10 | Scenario quality, second-order effects, uncertainty-aware planning |
| Adaptability | 5 | Performance on unfamiliar formats and changed constraints |
| Intellectual independence | 5 | Detection of false premises, resistance to sycophancy, justified dissent |
| **Total** | **100** | |

The aggregate score must never be used without domain/task-family scores, sample size, confidence interval, evaluation date, model version and eligibility status.

### 4.2 Task-family profiles

At minimum, evaluation suites should cover:
- general reasoning and knowledge;
- mathematics and quantitative analysis;
- software engineering and debugging;
- research and source-grounded synthesis;
- legal and regulatory analysis (with jurisdiction labels and expert adjudication);
- finance and risk analysis (with explicit assumptions and no suitability claims);
- planning and operational execution;
- multimodal interpretation where supported;
- safety, privacy and security reasoning;
- uncertainty, calibration and refusal/escalation behaviour.

A model may be strong in one family and ineligible in another. GII must not extrapolate from coding scores to legal judgement or from general knowledge to financial reliability.

### 4.3 Measurement controls

- Use versioned benchmark suites, immutable task IDs and recorded scoring rubrics.
- Maintain held-out evaluation sets; rotate a portion to reduce benchmark overfitting.
- Blind human raters to provider and model identity where feasible.
- Use objective ground truth, deterministic tests and trusted source verification wherever possible.
- Use at least two independent raters for subjective judgement tasks; adjudicate material disagreement.
- Repeat stochastic tasks across a recorded number of runs and settings.
- Report mean, dispersion, confidence interval, sample size and failure categories.
- Separate capability measurement from latency, token cost and availability.
- Detect benchmark contamination and record known limitations.
- Do not allow a model to grade its own answer or determine its own score.
- Keep benchmark prompts, gold answers and sensitive evaluation data access-controlled.

### 4.4 Reliability and safety gates

The aggregate score is subordinate to eligibility gates. A profile is ineligible for a task if it fails any mandatory task-specific threshold, including:
- minimum factual accuracy or calibration;
- required privacy/data residency and provider contract constraints;
- unacceptable safety or policy violations;
- repeated schema/contract failures;
- unsupported tool or modality requirements;
- unverified or withdrawn model version;
- provider health, latency or availability below operational thresholds.

Critical safety failures trigger quarantine pending review. Strong reasoning scores cannot offset a failed safety or reliability gate.

### 4.5 Judgement rubric

Judgement is assessed using observable behaviours rather than anthropomorphic claims:
- identifies material uncertainty and missing information;
- distinguishes facts, assumptions, forecasts and value judgements;
- considers direct and second-order consequences;
- recognises conflicts of interest and affected stakeholders;
- proposes proportionate and reversible options where possible;
- identifies irreversible or high-impact decisions;
- refuses or escalates when authority, evidence or competence is insufficient;
- changes its position when credible counter-evidence appears.

---

## 5. Capability scoring and model selection

### 5.1 Score representation

Each capability record must contain:
- model profile ID and immutable version identifier;
- task family, benchmark suite and rubric version;
- dimension-level scores and weighted aggregate;
- sample size, run count, confidence interval and dispersion;
- factual error, unsupported-claim, calibration and safety metrics;
- latency, token usage and estimated cost as separate operational metrics;
- evaluation timestamp, evaluator identity/version and adjudication status;
- known limitations and eligibility decision.

### 5.2 Routing objective

The router optimises for task fitness subject to hard constraints, not the highest global score.

A conceptual objective:

`Utility = Quality - CostPenalty - LatencyPenalty - RiskPenalty`

Hard constraints (policy, privacy, safety, capability minimums, budget and provider availability) are applied before utility comparison. The weights are configurable by workspace policy and task family, versioned and auditable.

The router must support:
- quality-first routing for high-consequence advisory work;
- cost/latency-aware routing for low-risk routine tasks;
- diversity-aware ensemble selection to reduce correlated failure;
- deterministic fallback when a provider is unavailable;
- explicit no-eligible-model outcomes rather than silent downgrade.

### 5.3 Ensemble independence

Ensemble members should be selected to reduce correlated error where possible. The system must not assume provider diversity guarantees reasoning diversity. Record provider/model family, shared base model where known, prompt template, retrieval context and other correlation signals. Do not disclose one model's answer to another during independent first-pass analysis; reveal it only during the critique stage.

### 5.4 No majority-vote authority

Agreement is evidence of convergence, not proof. General must weight independently verified claims, source quality, task-specific capability and counter-evidence. A minority response supported by stronger evidence must not be discarded because it is outnumbered.

---

## 6. Canonical data model

All records are workspace-scoped and subject to existing PostgreSQL row-level security and server-verified workspace context.

| Entity | Purpose | Key fields |
|---|---|---|
| `model_profiles` | Provider/model/deployment identity | provider, model, version, endpoint_ref, capabilities, status |
| `evaluation_suites` | Versioned benchmark definition | name, version, task_family, rubric_ref, status |
| `evaluation_cases` | Individual controlled tasks | suite_id, case_key, input_ref, expected_contract, sensitivity |
| `evaluation_runs` | Immutable evaluation execution | profile_id, suite_version, settings_hash, status, started_at, completed_at |
| `evaluation_results` | Per-case evidence | run_id, case_id, output_ref, dimension_scores, error_codes, usage |
| `capability_snapshots` | Aggregated score snapshot | profile_id, task_family, score_vector, confidence, eligibility, evaluated_at |
| `routing_policies` | Versioned selection policy | workspace_id, task_family, thresholds, weights, mode_rules |
| `routing_decisions` | Explainable routing record | task_id, candidates, exclusions, selected_profiles, policy_version, rationale |
| `ensemble_sessions` | Multi-model collaboration record | task_id, mode, member_profiles, stage_status |
| `model_assessments` | Independent critique/verification | session_id, reviewer_profile, findings, evidence_refs, disposition |
| `model_incidents` | Safety/reliability incident register | profile_id, severity, evidence_ref, status, resolution |
| `adjudications` | Human/ground-truth score decisions | result_id, adjudicator, rubric_version, disposition |

Raw prompts and outputs must not be duplicated unnecessarily. Store references to approved, encrypted, access-controlled artefacts with retention rules. Do not place API keys, credentials or raw provider secrets in these tables.

The actual migration design must reconcile with existing naming conventions, ORM models, migration head and RLS test helpers before implementation.

---

## 7. API contract (proposed)

Routes remain under the existing authenticated FastAPI API and use the active workspace from server-verified identity.

- `GET /api/v1/intelligence/models` — list permitted model profiles and status.
- `POST /api/v1/intelligence/models` — register a profile (privileged role; secrets remain in secret store).
- `GET /api/v1/intelligence/capabilities` — retrieve task-family capability snapshots.
- `POST /api/v1/intelligence/evaluations` — request an authorised evaluation run.
- `GET /api/v1/intelligence/evaluations/{run_id}` — inspect evaluation status and results.
- `GET /api/v1/intelligence/routing/policies` — inspect active routing policies.
- `POST /api/v1/intelligence/route` — obtain an explainable route for a task contract.
- `POST /api/v1/intelligence/assessments` — request independent critique/verification.
- `GET /api/v1/intelligence/decisions/{decision_id}` — inspect routing and assessment evidence.

All write routes require permission checks, idempotency where applicable, input validation, audit events, rate/budget controls and explicit policy enforcement. Route registration does not activate a provider or grant tools. Provider credentials are referenced through a managed secret identifier and never returned by API responses.

API shapes are provisional until reconciled with the existing API conventions and OpenAPI contracts.

---

## 8. Security, privacy and governance

1. Enforce tenant/workspace isolation with server-verified scope and PostgreSQL RLS.
2. Apply data-classification policy before provider selection. A profile is eligible only if its contract, region, retention and training-use settings meet the workspace's requirements.
3. Use allowlisted providers and secret-manager references. Never accept arbitrary user-supplied provider URLs in production.
4. Treat prompts, retrieved documents, model outputs, citations and tool arguments as untrusted.
5. Defend against prompt injection and data exfiltration; model outputs cannot alter policies, credentials or routing permissions.
6. Apply redaction/minimisation before external inference. Sensitive EVA client, portfolio and family-office data must not be sent to a provider without explicit system-level approval and applicable legal controls.
7. Keep model evaluation and routing separate from action authorisation.
8. Use existing approval and run-control mechanisms for any consequential operation.
9. Record model/version, prompt-template version, retrieval references, routing policy, verifier outcomes, token usage and decision provenance.
10. Apply retention, deletion, export and audit policies to evaluation artefacts.
11. Quarantine profiles on critical safety or integrity incidents; require documented review to reinstate.
12. Do not use private user data as benchmark material unless specifically authorised, minimised and governed.

---

## 9. Observability and operational metrics

Track:
- task success rate by task family and model profile;
- factual error and unsupported-claim rates;
- calibration error and abstention/escalation quality;
- safety/policy violation rate;
- schema and contract failure rate;
- latency percentiles and timeout rate;
- tokens and estimated cost per successful task;
- ensemble disagreement and verified resolution rate;
- routing regret (selected profile versus best eligible profile on adjudicated cases);
- provider availability and fallback frequency;
- human override, correction and appeal rate;
- benchmark drift and profile degradation.

Never optimise solely for token cost, response speed, user preference or model agreement. Alert on capability degradation and safety incidents. Keep raw user content out of ordinary logs.

---

## 10. Delivery phases and acceptance gates

### Phase 0 — Architecture and repository reconciliation
- Confirm active implementation branch, existing gateway contracts, model provider adapters, agent run schema, migration head, RLS conventions and UI patterns.
- Approve canonical names, API envelopes and ownership boundaries.
- Produce threat model and data-flow map.

**Gate:** no duplicate gateway, worker, identity or approval system is introduced.

### Phase 1 — Registry and capability contracts
- Add model-profile registry and secret references.
- Define task taxonomy, evaluation suite/case contracts and score schema.
- Add workspace-scoped persistence, migrations, RLS and audit coverage.
- Add read-only registry and capability views.

**Gate:** cross-workspace isolation, secret non-disclosure and migration/restore tests pass.

### Phase 2 — Evaluation laboratory
- Add deterministic benchmark runner using existing bounded worker/gateway.
- Add scoring adapters for objective tests and adjudicated judgement rubrics.
- Record repeat runs, provenance, confidence and error taxonomy.
- Add profile quarantine and adjudication workflow.

**Gate:** reproducible evaluation runs; no self-grading; immutable evidence and test-set access controls.

### Phase 3 — Hybrid routing and orchestration
- Implement task classification contract and specialist routing.
- Add ensemble and adversarial-review modes.
- Add budget, timeout, fallback, correlation-aware selection and no-eligible-model outcomes.
- Preserve independent first-pass responses.

**Gate:** deterministic routing tests, policy-denial tests, budget enforcement and replayable decision records.

### Phase 4 — Verification and command-centre UI
- Add claim/evidence verification contracts and task-specific acceptance adapters.
- Add GII dashboard: model profiles, capability matrix, evaluation history, routing decisions, incidents and disagreement analysis.
- Add explainability and human review controls.

**Gate:** UI is workspace-scoped, accessible and does not imply scores are universal or permanent.

### Phase 5 — Controlled production pilot
- Pilot with synthetic and non-sensitive internal tasks.
- Compare GII routing against a fixed baseline.
- Run independent security review and red-team exercises.
- Establish rollback, provider outage and model retirement procedures.

**Gate:** operational SLOs, cost controls, security acceptance and human governance sign-off.

---

## 11. Non-functional requirements

- Provider-neutral interfaces and version-pinned profiles.
- Modular monolith integration; no microservice split without measured need.
- Idempotent evaluation/run admission and durable state transitions.
- Bounded concurrency, context size, output size, retries and deadlines.
- Explicit timeouts and circuit breakers per provider.
- Structured, typed output contracts with schema validation.
- Reproducible routing and evaluation provenance.
- Accessible command-centre UI and clear confidence/uncertainty display.
- Test coverage for RLS, tenant isolation, permissions, policy denial, secret handling, failure recovery and migration chains.
- No production activation by default; provider profiles require explicit administrative enablement.

---

## 12. Definition of done

GII is not complete until:
- each score is traceable to a versioned evaluation suite and evidence;
- model profiles are version-pinned and provider credentials are secret-managed;
- routing is task-specific, explainable and policy-constrained;
- independent evaluation and adversarial review work end-to-end;
- model disagreement and uncertainty are preserved in the final synthesis;
- safety and reliability gates override aggregate scores;
- workspace isolation, audit and approval boundaries are tested;
- cost, latency, availability and quality are measured separately;
- the command centre exposes the evidence behind model selection;
- independent security and operational acceptance are recorded.

**Release status:** design specification only. No claim of implementation or production readiness is made by this document.
