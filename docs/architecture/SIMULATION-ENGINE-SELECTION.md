# PENTAGON Simulation & Foresight — Engine Selection Assessment

- **Status:** Preferred engine selected for a bounded proof of concept; production approval not granted
- **Assessment date:** 2026-12-14
- **Decision reference:** ADR-0001
- **Method:** Source-level architecture, dependency, licence and integration review
- **Implementation update:** An isolated Mesa POC package has been added under `simulation-poc/`. The initial GitHub Actions run installed Mesa 3.5.4 and passed 15 tests plus CLI smoke checks under Python 3.12 and 3.13. A follow-up workflow adds a non-root, no-network Docker smoke test and scale benchmark; its result is pending.
- **Important limitation:** No production capacity, latency, cost or forecast-accuracy benchmark has been completed.

## 1. Executive decision

**Use Project Mesa as the preferred core agent-based modelling (ABM) runtime for PENTAGON's first domain-specific simulation proof of concept. Build the PENTAGON-specific world model, domain agents, evidence graph, LLM interaction policy, evaluation and reporting ourselves.**

Keep CAMEL-AI OASIS as a possible optional subsystem for simulations whose research question genuinely requires social-media dynamics (content creation, replies, follows, recommendations, reposts, engagement and information diffusion). Do not make it the general geopolitical or economic simulation engine.

Do not adopt the complete MiroFish application as the PENTAGON foundation. Use it as a product/workflow reference only. Its current repository is AGPL-3.0, its backend has a hard dependency on Zep Cloud for graph memory, and the inspected application factory exposes material integration/security concerns that require substantial remediation before it could be considered for a multi-tenant institutional platform.

This is a **source-level architecture selection**, not proof that Mesa already produces credible geopolitical or financial forecasts. A Mesa proof of concept, historical validation and security testing remain mandatory.

## 2. What is being compared

| Candidate | Actual role | Proper comparison |
|---|---|---|
| MiroFish | Full workflow/product: source ingestion, ontology/world graph, persona creation, OASIS simulation, graph-memory updates, report generation and interactive agent interrogation | Complete product reuse versus building PENTAGON's own application layer |
| OASIS | LLM-driven social-platform simulation runtime | Optional social interaction subsystem |
| Mesa | General-purpose Python ABM framework with agents, spaces, schedules, data collection, batch execution and analysis | Core domain simulation runtime |
| PENTAGON-native domain layer | Our scenario, evidence, actor, policy, domain transition and evaluation models built on the selected runtime | The intellectual property and operating logic we must own |

MiroFish itself uses OASIS; they are not independent, like-for-like engines. The original MiroFish backend requirements inspected in this assessment pin camel-oasis 0.2.5 and camel-ai 0.2.78, while the current OASIS repository and package metadata identify OASIS 0.2.6 and CAMEL 0.2.90. This is a version-drift and maintenance item to account for if evaluating the complete application.

## 3. Evidence reviewed

### 3.1 MiroFish

Reviewed:
- Original repository README and workflow.
- backend/requirements.txt.
- backend/app/__init__.py.
- backend/app/config.py.
- Graph API and graph-builder service.
- Simulation API and simulation runner.
- Zep graph-memory updater.
- LLM client.
- .env.example.
- Repository LICENSE.

Findings:
- MiroFish implements a high-level pipeline: ontology extraction, graph construction, entity/persona preparation, dual Twitter/Reddit simulation, graph-memory updates, report generation and interactive agent/report conversations.
- The graph builder directly uses the Zep Cloud SDK. Configuration requires ZEP_API_KEY; configuration validation explicitly rejects ZEP_API_URL and states that only Zep Cloud is supported.
- The inspected backend requirements use Flask, Flask-CORS, OpenAI-compatible model access, zep-cloud 3.25.0, camel-oasis 0.2.5 and camel-ai 0.2.78.
- The inspected Flask application factory applies wildcard CORS to /api/*, uses request logging that can log JSON request bodies at debug level, and does not show an authentication middleware or identity integration when registering the API blueprints. The inspected configuration also provides a fixed fallback Flask SECRET_KEY. This is not a complete security audit of every route, but it is sufficient to reject direct deployment behind PENTAGON's trust boundary without further review and hardening.
- The simulation runner is a substantial application-specific subsystem managing subprocess execution, Twitter/Reddit activity, progress state, files and Zep graph-memory updates. This is more than a neutral engine adapter.
- The repository licence is AGPL-3.0. The implications of using, modifying, combining or providing network access to a covered work in a proprietary service require qualified legal review. This assessment does not offer a legal conclusion.

Conclusion: MiroFish is useful as a functional reference for how an end-to-end simulation product can be organised. It is not a suitable drop-in PENTAGON service. Do not copy its source into PENTAGON or make it a production dependency at this stage.

Source references:
- https://github.com/666ghj/MiroFish
- https://github.com/666ghj/MiroFish/blob/main/LICENSE
- https://github.com/666ghj/MiroFish/blob/main/backend/requirements.txt
- https://github.com/666ghj/MiroFish/blob/main/backend/app/__init__.py
- https://github.com/666ghj/MiroFish/blob/main/backend/app/config.py

### 3.2 CAMEL-AI OASIS

Reviewed:
- Repository README and examples.
- pyproject.toml.
- Platform and environment documentation.
- Agent graph and social-agent documentation.
- LICENSE.
- Current PyPI release metadata.

Findings:
- OASIS 0.2.6 is published under Apache-2.0 and supports Python >=3.10,<3.15.
- Its core abstractions include an agent graph, social agents, model backends, available social actions, a simulation environment, step execution and SQLite activity persistence.
- Its built-in platform types are Twitter-like and Reddit-like. The action set is explicitly social: create posts/comments, like/dislike, follow/mute, search users/posts, trend and refresh.
- Documentation permits a custom Platform instance. This provides extension potential, but creating an economic or geopolitical environment would still require implementing and validating a domain-specific platform/action model; it does not make the built-in social platform a general-purpose economic ABM.
- The package declares a broad dependency set, including pandas, igraph, cairocffi, Pillow, unstructured, sentence-transformers, Neo4j, CAMEL, OAuth and MCP packages. The actual deployment footprint must be measured and unnecessary optional/runtime dependencies challenged before production use.
- The PyPI page for 0.2.6 reports no release-file provenance. Pin exact versions and hashes, inspect the resolved dependency graph and verify artifacts in the supply-chain process before use.

Conclusion: OASIS is a credible optional choice for controlled public-opinion and social-network interaction experiments. It is not selected as the core engine for regional trade, infrastructure, institutional or portfolio-risk models.

Source references:
- https://github.com/camel-ai/oasis
- https://github.com/camel-ai/oasis/blob/main/pyproject.toml
- https://github.com/camel-ai/oasis/blob/main/docs/key_modules/platform.mdx
- https://github.com/camel-ai/oasis/blob/main/docs/key_modules/environments.mdx
- https://github.com/camel-ai/oasis/blob/main/examples/quick_start.py
- https://github.com/camel-ai/oasis/blob/main/LICENSE
- https://pypi.org/project/camel-oasis/

### 3.3 Project Mesa

Reviewed:
- Mesa repository and current stable release information.
- Mesa 3.5.4 pyproject.toml and Apache-2.0 licence.
- Mesa 3.5.4 modelling and overview documentation.
- Mesa documentation for event scheduling, batch runs, agent sets and analysis.

Findings:
- Mesa is a general-purpose agent-based modelling framework rather than a pre-built social-media simulation product.
- Its modelling primitives support custom agents and models, agent activation, discrete and network spaces, continuous space, time advancement and scheduled events.
- Its analysis tools support data collection and repeated batch runs over parameter combinations and random-number generator seeds.
- Mesa 3.5.4 is the latest stable Mesa 3 release identified in the reviewed project release information. Mesa 4.0 is a pre-release/development line and is not selected.
- Mesa 3.5.4 declares Python >=3.12 and Apache-2.0 in its project metadata. The upstream documentation identifies Mesa 3 as the stable line, while the 3.5.4 package metadata still carries an Alpha development-status classifier. Treat this as a POC candidate and review maintenance/support status before production approval.
- Mesa does not provide MiroFish's end-to-end document ingestion, knowledge graph extraction, long-term social memory, persona-generation workflow or turnkey LLM social interactions. PENTAGON must own those application/domain layers.
- Mesa does not certify the behaviour or predictive validity of any model written on top of it. Model validity remains our responsibility.

Conclusion: Mesa provides the best fit for a domain model whose state transitions, constraints, causal assumptions and quantitative outputs must be explicitly defined, repeatable and testable. It is selected as the first core-engine proof-of-concept candidate, subject to dependency, Python-baseline and model-validation gates.

Source references:
- https://github.com/mesa/mesa
- https://github.com/mesa/mesa/releases
- https://github.com/mesa/mesa/blob/v3.5.4/pyproject.toml
- https://github.com/mesa/mesa/blob/v3.5.4/docs/overview.md
- https://github.com/mesa/mesa/blob/v3.5.4/LICENSE
- https://mesa.readthedocs.io/stable/

## 4. Decision matrix

Ratings are qualitative architectural-fit judgements based on the source review. They are not measured performance scores.

| Criterion | Full MiroFish | OASIS alone | Mesa + PENTAGON domain layer |
|---|---|---|---|
| General economic/geopolitical ABM fit | Low | Low–Medium | High |
| Social-media interaction realism | High | High | Requires a separately modelled layer |
| Deterministic/rule-based domain transitions | Requires rework | Requires custom platform/model | High fit |
| Batch runs and quantitative collection | Application-specific / needs validation | Social simulation data in SQLite | Native modelling and batch-analysis support |
| Knowledge ingestion and ontology building | Built in, but Zep-bound | Not a turnkey feature | PENTAGON builds and governs this layer |
| Model-provider governance through Roy AI Gateway | Requires adaptation | Requires adapter integration | Directly designed into our Mesa agent/model layer |
| Tenant/security integration | Major rework | PENTAGON wrapper required | PENTAGON wrapper required |
| Commercial licence fit | AGPL-3.0 legal review | Apache-2.0, subject to dependency review | Apache-2.0, subject to dependency review |
| External managed memory dependency | Zep Cloud required by inspected configuration | Not required by the documented core environment | Not required |
| Control over domain intellectual property | Medium | Medium | High |
| Time to a narrowly scoped domain POC | Potentially fast for social demos; costly to harden | Fast for social interactions; custom domain model still needed | Moderate; domain model must be authored |
| Recommended role | Reference only | Optional public-opinion component | Preferred core POC engine |

## 5. Recommended PENTAGON design

### 5.1 Ownership

PENTAGON owns:
- Scenario definitions, versions, objectives and assumptions.
- Evidence snapshots and provenance references.
- Actor archetypes and domain constraints.
- World state and event relationships.
- Simulation lifecycle, budgets, worker control and audit.
- LLM reasoning policy and Roy AI Gateway routing.
- Quantitative evaluation, reporting and approval workflows.

Mesa supplies modelling primitives and execution mechanics. It does not own PENTAGON's domain semantics or authoritative simulation record.

OASIS may be registered later as a separate optional provider for explicitly social-network-oriented submodels. Its output must be linked as a component result, not treated as a system-wide forecast.

### 5.2 LLM allocation

Do not call an LLM for every agent action or every simulation tick by default.

Use deterministic, versioned transition functions for:
- Capacity, throughput, inventory, delay and cost changes.
- Resource constraints and allocation.
- Financial balances and cash-flow effects.
- Explicitly defined regulatory and policy rules.
- Network propagation where a defined mathematical model is appropriate.

Use Roy AI Gateway for bounded tasks where language reasoning adds value:
- Extracting candidate entities and relations from approved source material.
- Producing a structured scenario assumption proposal for human review.
- Generating a synthetic actor's bounded decision proposal.
- Modelling negotiation or narrative response at selected decision points.
- Explaining results and identifying contradictions.

Every LLM-proposed action is validated against the domain model before it can change simulated state. The runtime records model, prompt/template, input evidence references, structured output and validation result. Models never write directly to source applications.

### 5.3 Initial storage

Do not introduce a graph database solely because MiroFish uses one.

Use:
- PENTAGON PostgreSQL for simulation control records, scenario versions, agent definitions, event metadata, evidence references and results.
- Relational node/edge tables or bounded JSONB for initial world relationships.
- Object storage for immutable source snapshots, large event histories and exports.
- Redis only for transient coordination and queueing.

Reconsider a graph database after profiling shows material graph traversal/query limitations.

### 5.4 Runtime packaging

- Pin Mesa 3.5.4 for the first POC; do not use Mesa 4 pre-releases.
- Build the Mesa worker as an isolated execution image.
- Use Python 3.12 or later for the worker; do not silently force an incompatible Python baseline on the rest of PENTAGON.
- Route any language-model work through Roy AI Gateway.
- Run each simulation in an isolated workspace/run context with explicit CPU, memory, wall-clock, agent-count, iteration and monetary/token limits.
- Persist the model configuration and random seed. For LLM-assisted runs, record stochastic inputs and report a reproducibility envelope rather than claiming deterministic replay.
- Keep simulation workers without write-capable credentials to CEEYU, ORBIT, OXCART or EVA.

## 6. Scenario benchmark specification

The following two scenarios define the first comparable POC workload. They are benchmark designs, not executed simulation results.

### Benchmark A — East African regional trade and infrastructure disruption

**Question:** How do different classes of regional economic actors respond to a specified disruption affecting one or more trade corridors, and which assumptions most influence propagation of delay, cost and capacity impacts?

Synthetic or public-input actor archetypes:
- Port and terminal operators.
- Customs and border authorities.
- Freight forwarders and shipping lines.
- Road and rail logistics operators.
- Fuel and input suppliers.
- Importers/exporters.
- Banks and insurers.
- Public agencies and regional institutions.

State variables:
- Route and facility capacity.
- Transit time and delay.
- Inventory and buffer days.
- Freight and fuel cost.
- Available working capital.
- Alternative-route availability.
- Exposure by commodity or sector.

Interventions:
- Temporary route/facility capacity reduction.
- Alternative corridor availability.
- Border processing delay.
- Fuel-cost shock.
- Time-limited policy or operational response.

Outputs:
- Distribution of end-to-end delay and cost changes.
- Capacity bottlenecks and rerouting pressure.
- Inventory-shortage incidence under explicit assumptions.
- Actor/sector exposure and sensitivity rankings.
- Assumptions that materially change the outcome.

Data boundary:
- CEEYU may later supply approved public signals and source reports.
- ORBIT may later supply relevant validated geospatial observations and provenance.
- A curated transport-network, facility-capacity and trade-flow dataset is an additional dependency; do not assume ORBIT currently contains all required network topology or commercial capacity data.
- Initial POC uses synthetic values and clearly declared assumptions.

### Benchmark B — Tax-policy change and investment allocation

**Question:** Under alternative tax-policy assumptions, how do archetypal investors and institutions adjust investment, liquidity and cross-border allocation under stated legal, market and balance-sheet constraints?

Synthetic actor archetypes:
- Domestic and foreign institutional investors.
- Family-office investment committees.
- Banks and lenders.
- Property developers and asset operators.
- Corporates.
- Tax and regulatory authorities.
- Professional service providers.

State variables:
- After-tax returns by explicitly modelled asset class.
- Liquidity and funding constraints.
- Tax incidence under specified rules.
- Currency exposure and FX shocks.
- Investment hurdle rates.
- Capital-allocation limits.
- Debt-service and refinancing capacity.

Interventions:
- Alternative tax-rate/base/timing assumptions.
- Withholding or transaction-tax changes.
- FX and interest-rate shocks.
- Liquidity or financing constraints.
- Different policy transition periods.

Outputs:
- Capital-allocation changes under stated assumptions.
- Liquidity and funding stress.
- Asset-class and sector exposure.
- Sensitivity to tax interpretation, FX and financing assumptions.
- Winners/losers by synthetic actor archetype.

Data boundary:
- Initial POC uses synthetic archetypes and explicitly specified tax/financial assumptions.
- EVA client, family, entity and account data are excluded.
- Any later EVA integration requires its own purpose, authorisation, aggregation/de-identification and model-destination review.
- Quantitative tax, cash-flow and investment functions must be independently specified and validated; an LLM persona cannot invent tax law or portfolio returns.

## 7. POC test protocol

Run the same versioned scenario specification against the Mesa deterministic baseline and, only where the use case genuinely involves social-media diffusion, a bounded OASIS sub-experiment.

Control:
- Use synthetic inputs and fixed source snapshots.
- Version each scenario, actor archetype set, assumptions and model parameters.
- Use multiple random seeds and repeated runs.
- Establish a simple deterministic baseline before enabling LLM decisions.
- Freeze provider/model versions for each evaluation batch.
- Record CPU/RAM, wall time, iteration throughput, queue time, model calls, tokens and estimated model cost.
- Record failed runs, timeouts, retries, cancellation latency and result completeness.
- Test sensitivity to actor populations, assumptions, action ordering and initial conditions.
- Compare outputs against independent rule-based calculations and any available historical replay dataset.

Acceptance:
- All state changes satisfy domain invariants.
- Identical Mesa inputs and seeds reproduce deterministic results within the model/runtime contract.
- LLM-assisted results record all model and prompt versions and do not claim bit-for-bit determinism.
- Budget ceilings and termination limits are enforced.
- Every metric links to its definition, units, inputs and calculation version.
- Every output is clearly labelled as simulated.
- No numerical probability or expected value is published as calibrated without a defined target, validation set, repetitions, method and uncertainty reporting.
- No upstream/source-system record is modified.
- Cross-tenant access and worker isolation tests pass.

## 8. Initial Mesa POC CI and scale benchmark (2026-12-14)

The dedicated GitHub Actions run completed successfully:
- Python 3.12 and 3.13 matrix jobs: **16 tests passed in each job**.
- Mesa 3.5.4 installed successfully in both environments.
- Docker image built for both Python matrix jobs.
- Trade and tax/investment scenarios both completed inside the worker with network disabled, read-only root filesystem, 512 MB memory, one CPU, bounded PIDs and a small temporary filesystem.
- Python 3.12 job produced the benchmark artifact: `mesa-poc-benchmark-python-3.12`.

Synthetic trade-model benchmark, Mesa 3.5.4, Python 3.12.16, GitHub-hosted Linux runner, seed 42, 100 steps:

| Synthetic actors | Agent-steps | Run time | Agent-steps / second | Python heap peak |
|---:|---:|---:|---:|---:|
| 10 | 1,000 | 0.0066 s | 152,587 | 46 KB |
| 100 | 10,000 | 0.0303 s | 329,757 | 69 KB |
| 500 | 50,000 | 0.1282 s | 389,892 | 190 KB |

The memory column is Python `tracemalloc` peak, not total process RSS or container memory; the values must not be used as production capacity estimates. The run measured deterministic model transitions and Mesa data collection only. It did not measure API/queue overhead, database or object-storage I/O, model inference, live data retrieval, multi-tenant contention, long-duration stability or forecast validity.

The benchmark JSON is retained as a GitHub Actions artifact for 14 days and is linked to workflow run 49211947385. Repeatable deployment sizing requires a controlled target environment and broader resource measurements.

## 9. Risks and gates

| Risk | Control / gate |
|---|---|
| Mesa framework mistaken for a validated forecasting model | Independent domain model specification, historical replay, calibration and baseline comparisons |
| Mesa Python baseline conflicts with PENTAGON API runtime | Isolated Python 3.12+ worker image; explicit runtime contract |
| Mesa project metadata indicates Alpha status | Review release cadence, issues, maintenance and dependency policy before production |
| MiroFish AGPL-3.0 obligations | No source incorporation without qualified legal review and licence approval |
| OASIS dependency and artifact supply chain | Lock transitive dependencies, hashes, verify origin, scan SBOM and benchmark actual image footprint |
| LLM stochasticity and unsupported numerical claims | Deterministic transitions by default; bounded LLM decisions; repeated runs and uncertainty |
| Scenario inputs are incomplete or biased | Evidence register, explicit assumptions, coverage analysis and sensitivity tests |
| Sensitive EVA context enters third-party models | Excluded from first POC; separate data-governance and model-route approval |

## 10. Status and next engineering action

The source-level selection and bounded Mesa POC are complete. CI passed 16 tests on Python 3.12/3.13, built and exercised both restricted worker containers, and published an initial synthetic scale benchmark. The benchmark is directional only; empirical deployment resource, total-memory, cost and forecast-accuracy validation remain outstanding.

Next increment:
1. Reconcile the isolated POC worker with the PENTAGON API/runtime and dependency policy before any production integration.
2. Obtain passing Python 3.12 and 3.13 CI results for the Mesa package.
3. Benchmark startup, CPU/RAM, per-step throughput, run duration and cancellation under bounded loads.
4. Add historical replay and independent quantitative baselines where reliable datasets exist.
5. Route no LLM calls in the deterministic baseline. Add Roy AI Gateway decision proposals only after tests and baseline evaluation pass.
6. Evaluate OASIS separately only if the public-opinion/social-diffusion use case justifies its additional dependency and runtime surface.

Do not deploy a public service or merge a production dependency on the strength of this source-level assessment alone.
