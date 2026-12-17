# Roy AI Group — Target Ecosystem Architecture and PENTAGON Integration Blueprint

**Document status:** Approved design direction; implementation proposal  
**Prepared:** 12 December 2026  
**Owner:** Roy AI Group / Software Factory  
**Applies to:** PENTAGON, OXCART, Roy AI Platform, EVA, ORBIT and the wider product portfolio  
**Decision scope:** System boundaries, integration contracts, data ownership, identity, inference routing, orchestration and operational governance

## 1. Executive architecture decision

PENTAGON is to become the **executive intelligence and cross-system orchestration layer for Roy AI Group**. It is not to become a replacement for OXCART, EVA, ORBIT or any other product's domain system of record.

The ecosystem is to be organised around distinct responsibilities:

- **Roy AI Group** supplies portfolio direction, decision rights, product ownership and the Software Factory governance model.
- **OXCART** supplies the holding-company operating platform and, as its shared-platform scope is delivered, reusable platform services such as identity federation, API mediation, event delivery, notifications, audit primitives, billing primitives and developer tooling.
- **PENTAGON** supplies the executive experience, group-wide situational awareness, mission planning, cross-product orchestration, delegated work coordination, approvals and verified outcome reporting.
- **Roy AI Platform** supplies shared model inference, model routing, capability policy, provider controls, quotas and inference usage telemetry.
- **EVA, ORBIT, Hanawi, the hedge-fund platform, Trading Agent, USSD and other products** remain authoritative for their own domain records, policies and specialist workflows.

The governing rule is:

> **One coordinated ecosystem; multiple authoritative products; no unrestricted shared data pool.**

Products integrate through versioned APIs and governed events. They do not read or write one another's databases. PENTAGON stores cross-system references, mission state, approved context and orchestration evidence—not duplicate authoritative copies of every product's records.

This blueprint is consistent with the Roy AI Group Target Architecture and product portfolio starter kits in the OXCART Software Factory package. It adds the product-level decisions needed to make PENTAGON fit that wider architecture.

## 2. Source baseline and what is actually implemented

This section separates observed repository evidence from the target design.

### 2.1 PENTAGON

The current implementation branch provides identity and workspace tenancy, objectives and tasks, an advisory agent registry, policies, approvals, audit, run control, a restricted advisory worker and workspace token-unit budgets. The worker is an optional Ollama text-only advisory worker; the process-level child boundary is not a hostile-code sandbox.

The current PENTAGON README explicitly describes the worker as having no shell, browser, integration tools or external side-effect capability. The Integrations screen states that its registry is not connected to an API. The API application registers identity, passkeys, objectives, agents, audit, approvals and runtime routes, but no knowledge service or integration service.

Sources:
- [PENTAGON README](https://github.com/MsoliRoy/PENTAGON/blob/feat/phase-1-foundation/README.md)
- [PENTAGON architecture baseline](https://github.com/MsoliRoy/PENTAGON/blob/feat/phase-1-foundation/docs/architecture/PENTAGON_Architecture_Baseline.md)
- [PENTAGON implementation audit](https://github.com/MsoliRoy/PENTAGON/blob/feat/phase-1-foundation/docs/engineering/IMPLEMENTATION_AUDIT.md)
- [PENTAGON API registration](https://github.com/MsoliRoy/PENTAGON/blob/feat/phase-1-foundation/pentagon/api/app.py)
- [PENTAGON Integrations page](https://github.com/MsoliRoy/PENTAGON/blob/feat/phase-1-foundation/apps/web/app/%28console%29/integrations/page.tsx)

### 2.2 OXCART

The OXCART repository describes a local-first holding-company operating platform with corporate administration, projects, supervised AI workforce, governance, work items, commercial records and double-entry accounting. Its architecture is a modular monolith with PostgreSQL as the source of truth and Redis reserved for future queue/cache coordination.

The Roy AI Group Software Factory package inside OXCART also defines a wider target platform layer: identity federation, tenant/workspace primitives, API gateway, event delivery, notifications, audit framework, AI gateway, billing primitives and developer tooling. These are target shared-platform responsibilities; they must not be treated as already-delivered enterprise services merely because they appear in the target architecture.

A separate OXCART branch, `feature/roy-ai-gateway-integration`, contains a **disabled, platform-admin-only synthetic connectivity test** for Roy AI. The branch documentation explicitly says that it does not activate autonomous agent inference. This is not yet evidence of a general production OXCART-to-Roy-AI integration.

Sources:
- [OXCART README](https://github.com/MsoliRoy/oxcart/blob/main/README.md)
- [OXCART system map](https://github.com/MsoliRoy/oxcart/blob/main/docs/architecture/system-map.md)
- [Roy AI Group Target Architecture](https://github.com/MsoliRoy/oxcart/blob/main/Roy_AI_Group_Software_Factory_Master_Package/03_ARCHITECTURE/Target_Architecture.md)
- [OXCART Roy AI integration branch design](https://github.com/MsoliRoy/oxcart/blob/feature/roy-ai-gateway-integration/docs/architecture/roy-ai-gateway-integration.md)

### 2.3 Roy AI Platform

The `MsoliRoy/roy-ai-platform` repository documents Gateway 0.3.0 and an Ollama inference runtime on SV1. The Gateway is bound to loopback on SV1, Ollama has no host-published port, and the two communicate over a private inference network. The applications OXCART, EVA, PENTAGON and HANAWI have separate server-local credentials.

Important current qualification limits:

- The application policy registry currently has empty capability allowlists for all four applications. An open draft [Roy AI PR #18](https://github.com/MsoliRoy/roy-ai-platform/pull/18) proposes an OXCART-only, synthetic `integration_preview` route in an `evaluating` state. It explicitly leaves EVA, PENTAGON and HANAWI unauthorised, does not qualify the Qwen model and does not activate general-purpose agent traffic or live deployment. That draft is a useful first transport/capability test, not a gateway approval for PENTAGON.
- The only listed model is the legacy `local/qwen2.5:0.5b` alias.
- Capability routing is disabled for that legacy alias.
- The registry explicitly records that strict quality qualification is not complete and that qualification tests found material arithmetic and policy-decision weaknesses.
- The application request quotas are policy ceilings, not measured demand or throughput guarantees.
- The documented inference concurrency on SV1 is one request at a time.

Therefore, a capability being *defined* is not the same as that capability being *qualified*, *enabled* or *approved for a data class*. The small SV1 model must not be treated as the quality target or capacity target for the portfolio.

Sources:
- [Roy AI Platform README](https://github.com/MsoliRoy/roy-ai-platform/blob/main/README.md)
- [Roy AI Platform architecture](https://github.com/MsoliRoy/roy-ai-platform/blob/main/docs/ARCHITECTURE.md)
- [Gateway application policies](https://github.com/MsoliRoy/roy-ai-platform/blob/main/gateway/config/application_policies.json)
- [Gateway model registry](https://github.com/MsoliRoy/roy-ai-platform/blob/main/gateway/config/model_registry.json)
- [Production workload intelligence](https://github.com/MsoliRoy/roy-ai-platform/blob/main/docs/PRODUCTION_WORKLOAD_INTELLIGENCE.md)

### 2.4 EVA and ORBIT

The Software Factory portfolio register classifies EVA as a highly restricted wealth-data product, with household/entity-level authorisation. Its product brief covers families, people, legal entities, assets, liabilities, portfolios, cash flow, tax, succession, insurance, real estate and reporting.

The connected repository inventory exposes separate legacy `MsoliRoy/backend` and `MsoliRoy/web` repositories, but this review did not establish a single current, authoritative EVA deployment/repository contract. EVA's runtime and API surface must therefore be reconciled before integration is enabled. A product brief or an old README is not proof of a current service contract.

ORBIT has a repository with geospatial catalogue, AOI, processing, observation and candidate-event concepts. Its integration-contract document names PENTAGON, OXCART, EVA and Roy AI as planned consumers, but says no application clients or grants are currently provisioned. Candidate intelligence events are not confirmed events; observation validation, human review, calibrated confidence and severity are explicit prerequisites.

Sources:
- [EVA product brief](https://github.com/MsoliRoy/oxcart/blob/main/Roy_AI_Group_Software_Factory_Master_Package/08_PRODUCT_STARTER_KITS/EVA.md)
- [Roy AI Group portfolio register](https://github.com/MsoliRoy/oxcart/blob/main/Roy_AI_Group_Software_Factory_Master_Package/00_PORTFOLIO_REGISTER.json)
- [ORBIT integration contracts](https://github.com/MsoliRoy/ORBIT/blob/main/docs/INTEGRATION_CONTRACTS.md)
- [ORBIT architecture](https://github.com/MsoliRoy/ORBIT/blob/main/docs/ARCHITECTURE.md)

## 3. Target system topology

The following is a logical architecture. It does not require every box to become an independently deployed microservice.

```text
                    ROY AI GROUP / SOFTWARE FACTORY
             Portfolio direction · Product owners · Stage gates
                                   |
                                   v
                         PENTAGON EXECUTIVE DESK
              Ask · Brief · Plan · Coordinate · Decide · Verify
                                   |
                     +-------------+-------------+
                     |                           |
                     v                           v
            INTELLIGENCE / PLANNING         KNOWLEDGE / CONTEXT
            Intent interpretation           Scoped retrieval
            Plan and task graph             Document references
            Specialist routing              Decision provenance
            Evaluation and verification     Permission-filtered memory
                     |                           |
                     +-------------+-------------+
                                   |
                                   v
                    GOVERNANCE AND ORCHESTRATION
             Policy · Approvals · Mission state · Audit · Kill switch
                                   |
                                   v
                  OXCART SHARED PLATFORM CONTRACTS
          API mediation · Service identity · Event delivery/outbox
          Notifications · Audit correlation · Billing primitives
                                   |
              +--------------------+---------------------+
              |                    |                     |
              v                    v                     v
         OXCART DOMAIN           EVA DOMAIN            ORBIT DOMAIN
         Corporate ops           Wealth records        Geospatial data
         Engineering             Household/entity      AOIs, scenes,
         Projects                permissions            validated events
              |                    |                     |
              +--------------------+---------------------+
                                   |
                      Other product-owned systems
                Hanawi · Hedge Fund · Trading · USSD · Cloud

        SHARED INFERENCE SERVICE — ROY AI PLATFORM
        Invoked by approved product backends through app-specific identity
        Capability registry · Model routing · Data-class policy · Quotas
        Provider controls · Inference audit/usage · Evaluation evidence
        (It is a shared service, not a business-data store or orchestrator.)
```

The Roy AI Gateway is conceptually a shared horizontal service and may be drawn beside the platform contracts rather than beneath the product domains: all participating product backends use it for inference. Its placement in the diagram is not a trust hierarchy. Each product's data and authorisation boundary remains authoritative.

## 4. System responsibilities and authoritative ownership

| System | Owns and decides | PENTAGON may do | PENTAGON must not do |
|---|---|---|---|
| Roy AI Group / Software Factory | Portfolio priorities, product accountability, capital/stage-gate decisions | Present portfolio evidence, prepare decision packs, track approved actions | Silently replace accountable owners or stage-gate approvals |
| PENTAGON | Cross-system missions, objectives, plans, orchestration metadata, approvals it governs, executive context references | Coordinate, prioritise, ask, route, monitor, explain and verify | Become the universal source of product truth or unrestricted data lake |
| OXCART | Holding-company operations, corporate/project/work-item records, commercial and accounting records; shared platform contracts as delivered | Read authorised status; propose or request governed OXCART operations | Connect directly to OXCART's database or rewrite its accounting/project source records |
| Roy AI Platform | Model registry, capability qualification, provider routing policy, inference quotas and usage metadata | Request an approved capability through the PENTAGON application identity | Call Ollama/provider endpoints directly or override model/data-class policy |
| EVA | Family, household, legal-entity, portfolio, tax, insurance, property and client records | Consume approved summaries or references for a specific authorised purpose | Copy broad client/portfolio datasets into general PENTAGON memory or decide domain entitlements |
| ORBIT | Source catalogue, AOIs, processing jobs, observations, validation and geospatial event lifecycle | Consume authorised, versioned, governed event envelopes and evidence references | Rewrite ORBIT observations, promote candidates to confirmed events or claim model commentary is a detection |
| Hanawi | Learner, parent, class, assessment and education records | Surface only explicitly permitted institutional status | Mix child/learner information into general group memory or share it with unapproved models |
| Hedge Fund / Trading | Investment research, positions, mandates, order and live/paper execution records | Surface approved monitoring and prepare controlled analysis | Initiate live trades or bypass investment, pre-trade, investor or regulatory controls |
| USSD / Cloud | Subscriber/session/transaction records and infrastructure credentials/billing | Display health/exception metadata as authorised | Expose subscriber data, secret material or infrastructure control to general agents |

**Authority principle:** the originating system remains authoritative. PENTAGON may retain a reference, a permitted summary, an event receipt and the evidence of its own orchestration decision.

## 5. Resolve the OXCART / PENTAGON boundary

The term OXCART is used for both the holding-company operating platform and the wider shared-platform ambition. These are related but distinct bounded contexts and must be separated in architecture, product language and access policy.

### 5.1 OXCART Operating Platform

This is OXCART's own business operating product: corporate administration, divisions, cost centres, projects, engineering work, commercial records, accounting, internal AI governance and delivery operations.

Its database remains its system of record.

### 5.2 OXCART Shared Platform Services

This is the reusable technical capability set described in the Roy AI Group Target Architecture: identity federation, tenant/workspace primitives, API mediation, event delivery, notifications, audit correlation, billing primitives and developer tooling.

These services should be published as versioned contracts with named service owners, service-level objectives and migration rules. They may initially be implemented inside the OXCART modular monolith where appropriate; this blueprint does not require an early microservice split.

A product consumes a shared service through its API or event contract, not by querying OXCART internal tables. A service is not considered available to other products until its contract, authentication, authorisation, operational support and compatibility policy have passed acceptance.

### 5.3 PENTAGON's distinct role

PENTAGON owns the executive interaction and cross-system orchestration experience. It should not duplicate OXCART's work register, EVA's wealth records or ORBIT's intelligence observations.

PENTAGON creates cross-system missions, links them to product-native records, coordinates work and maintains a traceable view of the results.

## 6. Integration rules

### 6.1 No database coupling

- No product reads another product's PostgreSQL, SQLite or Redis directly.
- No cross-product database credentials.
- No shared schema for unrelated product domains.
- Data is retrieved or changed through an authenticated, versioned API or a governed event contract.
- Each product remains responsible for its own transactions, constraints, domain permissions and audit records.

### 6.2 Three integration patterns

**A. Synchronous read/query**

Use authenticated REST/OpenAPI contracts for bounded status, record and evidence queries. Read endpoints must enforce the source product's own user/service authorisation and return provenance metadata.

**B. Governed command**

Use a source-owned command endpoint for a state change. Require an idempotency key, explicit actor/service identity, target resource, typed parameters, expected version where relevant, approval reference when required and a result receipt. PENTAGON must not infer execution success from an HTTP request being accepted.

**C. Asynchronous event/workflow**

Use durable event delivery for status changes and long-running processes. Begin with a transactional outbox in each source system and a controlled relay/consumer. Introduce a dedicated message broker only when measured throughput, replay, fan-out or operational needs justify it. Redis cache state is not a substitute for a durable event ledger.

### 6.3 Canonical event envelope

Every cross-system event must carry at least:

- `event_id`: immutable unique identifier.
- `event_type`: namespaced, versioned event name.
- `schema_version`: contract version.
- `source_system` and `source_record_ref`: authoritative origin.
- `occurred_at` and `published_at`: UTC timestamps.
- `correlation_id` and optional `causation_id`: end-to-end traceability.
- `tenant_ref` / product scope: source-derived scope, never caller-invented authority.
- `data_classification` and permitted purpose.
- `payload`: minimum necessary event facts; sensitive record bodies should normally remain in the source product.
- `evidence_refs`: source records, observation IDs, document versions or immutable artefact references.
- `idempotency_key` and producer identity.

Consumers validate the schema, source identity, scope, age, classification and duplicate/idempotency state before acting. Unknown schema versions fail closed into a reviewable error/dead-letter path; they are not silently discarded or loosely coerced.

### 6.4 Integration registry

The PENTAGON integration registry must show, per connection:

- Product and environment.
- Named technical and data owner.
- Purpose and data classification.
- API base and contract/version.
- Authentication mode and secret reference (never the secret).
- Read scopes and command scopes separately.
- Allowed event types and schema versions.
- Rate and concurrency limits.
- Health, last successful call, latency/error trend and last contract verification.
- Activation state: `planned`, `configured`, `read-only`, `approval-required`, `write-enabled`, `suspended`.

A configured connection is not automatically authorised for data access or write operations.

## 7. Identity, workspace mapping and authorisation

### 7.1 Humans

The long-term direction is identity federation using a recognised OIDC issuer, consistent with the Software Factory target architecture. Product services remain responsible for domain authorisation.

Do not assume this identity provider or federation layer is already implemented. Until a tested central identity contract is deployed:

- Preserve the existing product authentication boundaries.
- Do not share signing secrets or copy authentication tables between products.
- Use explicit, controlled account linking where a person has identities in multiple products.
- Do not silently select a personal or corporate workspace when the target is ambiguous.

### 7.2 Machine identities

Every product-to-product integration has its own machine identity, audience, scopes, expiry/rotation and owner. A PENTAGON connector to OXCART is not the same identity as the PENTAGON connector to EVA. Roy AI application credentials are unique per client today and must remain separate; they must never be exposed to browser JavaScript or included in prompts.

The eventual OIDC service-to-service profile should use short-lived audience-bound tokens, not a universal group API key. Each service validates issuer, audience, expiry, subject and scopes.

### 7.3 Tenant and workspace mapping

PENTAGON organisation/workspace IDs are not automatically equal to OXCART tenant IDs, EVA household IDs or ORBIT tenant IDs.

Maintain an explicit, auditable mapping with:
- Source and destination system IDs.
- Link type and business purpose.
- Data owner/approver.
- Permitted read and command scopes.
- Effective date, expiry and revocation state.

A mapping is a reference, not a grant. Each source system still performs its own authorisation.

### 7.4 Personal versus institutional context

Personal Executive and Group Headquarters contexts remain isolated. Cross-context reporting is a separate permissioned operation with explicit scope, reason and audit record. There is no implicit global context and no default cross-workspace memory.

## 8. Roy AI as the single inference boundary

### 8.1 Required target

All model inference initiated by PENTAGON, OXCART, EVA, ORBIT or other participating products is routed through Roy AI Platform. Product backends request a qualified capability using their application identity. They do not call Ollama, OpenAI, Anthropic or another provider directly.

Roy AI owns:
- Application authentication and model/capability allowlists.
- Capability definitions and qualification state.
- Model/provider registry and routing.
- Data-class egress policy.
- Request/output limits, quotas and provider controls.
- Inference request IDs, token/latency/usage telemetry and model error metadata.
- Model qualification and regression evidence.

The product owns:
- User purpose and business context.
- Retrieval and source-system permissions.
- Prompt construction appropriate to the product.
- Output interpretation, review and domain validation.
- Any human decision and resulting business action.

### 8.2 Capability lifecycle

A capability must move through explicit states:

`defined → evaluated → qualified → allowlisted → enabled → monitored`

It may be suspended or rolled back at any time.

Quality evaluation must cover the intended domain, language, evidence use, arithmetic where relevant, hallucination, prompt injection, structured-output validity, latency, cost and failure behaviour. A capability may be qualified for synthetic/public information but remain unqualified for confidential or restricted data.

A model completion is advice, not an authorisation and not proof of a fact or an external action.

### 8.3 Immediate migration requirement

PENTAGON's current worker uses its own direct Ollama provider. This bypasses the shared Roy AI application policy, model registry, quotas and central usage controls. Replace that provider path with a Roy AI Gateway adapter behind a provider-neutral interface. Keep the worker's existing control-plane credential separate from the Roy AI application credential; the one-run child process must receive only the minimal model endpoint/configuration and task payload necessary, never the worker token or control-plane API credential.

This migration must not be enabled by changing a URL alone. The current Roy AI policy file has empty capability allowlists for OXCART, EVA, PENTAGON and HANAWI. The current model registry marks the Qwen 2.5 0.5B route as legacy, capability routing disabled and strict quality qualification incomplete. First select, evaluate and approve the capabilities and model routes. Until then, keep inference in synthetic/local testing and do not send real client, learner, investor or privileged corporate data.

### 8.4 Data-class routing

At minimum use: `public`, `internal`, `confidential`, `restricted`.

Every inference request declares its data class and purpose. The Gateway enforces the product's allowed data classes and provider egress rules. External provider routing remains disabled unless an explicit application, model, capability and data-class allowlist authorises it. A user-facing prompt cannot override those policies.

## 9. Knowledge and institutional memory

PENTAGON needs a knowledge service, but it must not become an unrestricted group data lake.

### 9.1 Sources and ownership

Knowledge is retrieved from product-owned systems, approved object storage and explicitly published group documents. Each item retains source system, source record/document ID, version, owner, classification, effective date, retention/deletion rules and access-control reference.

### 9.2 Retrieval and storage

PENTAGON may store:
- Search metadata and embeddings for approved content.
- Bounded summaries and mission-specific context snapshots where permitted.
- Source references, retrieval timestamps and provenance.
- Executive decisions and rationale authored or approved in PENTAGON.
- Cross-system mission and action receipts.

It must not indiscriminately ingest every EVA client record, trading position, learner record, subscriber event or system secret.

Retrieval applies source permissions before content enters a model prompt. Revocation, deletion, document supersession and workspace membership changes must propagate to the index and cached summaries. Derived data must inherit at least the source data's classification unless a documented review approves a different classification.

### 9.3 Evidence and answer design

Every material answer should show source links/references, retrieval time, assumptions, missing information and confidence limitations. PENTAGON should distinguish:
- Verified source fact.
- Source-derived summary.
- Model-generated inference.
- User-provided assumption.
- Unverified or conflicting information.

No model-generated assertion may be promoted to a source-system fact without domain validation.

## 10. Product integration sequence

Integration is staged. The existence of a repository or application credential does not mean the product is ready for production integration.

| Order | Product/service | First integration surface | Initial permission | Activation gate |
|---|---|---|---|---|
| 1 | OXCART | Corporate/project/work-item/release status APIs; GitHub delivery metadata | Read-only | API contract, service identity, tenant mapping, audit correlation and contract tests |
| 2 | Roy AI Platform | Health, synthetic capability preview, qualified capability inference | Synthetic only, then approved class | Capability qualification, per-app allowlist, private connectivity and usage reconciliation |
| 3 | PENTAGON knowledge | Approved documents and decision records | Read-only, classification-filtered | Provenance, ACL filtering, deletion/revocation and prompt-injection tests |
| 4 | EVA | Approved portfolio/property/reporting summaries | Read-only and purpose-bound | Canonical repository/runtime confirmed, household/entity permission mapping, privacy review and client-purpose controls |
| 5 | ORBIT | Validated observation/event references and evidence links | Read-only | OIDC client/grants, human review state, event calibration/provenance contract and tenant mapping |
| 6 | Hanawi | Institutional operational status, not raw learner data | Aggregated/read-only | Child-data impact assessment, safeguarding review, parent/teacher authority and approved model/data routes |
| 7 | Hedge Fund and Trading Agent | Risk/portfolio/strategy status and paper-trading evidence | Read-only initially | Investment mandate, regulatory perimeter, segregation, valuation/risk controls and explicit live/paper boundary |
| 8 | USSD and Cloud | Service health, approved billing and incident metadata | Read-only | Subscriber privacy, infrastructure IAM, secrets boundary and operational ownership |

### 10.1 OXCART first

The first end-to-end integration should be PENTAGON ↔ OXCART ↔ GitHub:
- PENTAGON asks for an OXCART release or workstream briefing.
- OXCART remains authoritative for work items, project state and audit.
- GitHub remains authoritative for repositories, commits, checks and pull requests.
- PENTAGON assembles a cited status and may propose a mission or escalation.
- A write command is a later, explicit, approved integration—not an inference side effect.

### 10.2 EVA second, with a strict read-only boundary

Before live integration, identify EVA's canonical repository, deployed service, API version, identity model and data classification. The separate legacy backend/web repositories are not sufficient proof of a current production contract.

The first use case should be a narrowly defined, permissioned executive summary or property exposure view. PENTAGON must not receive general-purpose household or client datasets. Each query must carry a purpose and be authorised at the EVA source.

### 10.3 ORBIT as evidence producer

PENTAGON may receive ORBIT's governed event envelopes, but it must preserve the distinction between catalogue scene, raw processing result, unvalidated observation, validated observation, candidate event and confirmed event. ORBIT's own reviewer and calibration gates remain authoritative. AI commentary must never change event lifecycle state.

## 11. Resilience, observability and operational controls

### 11.1 Reliability

- Bounded timeouts, retries with backoff and idempotency for every command.
- Circuit breakers and degraded read-only mode when a dependency is unhealthy.
- Durable outbox/event relay and replay with duplicate protection.
- Dead-letter and reconciliation queues for poison messages or ambiguous external outcomes.
- Per-integration rate/concurrency limits and fair scheduling.
- No unbounded fan-out from one executive request.
- Explicit per-mission cancellation, timeout and escalation.

### 11.2 End-to-end tracing

Propagate a correlation ID from the PENTAGON user request through the orchestrator, connector, source product, Roy AI request and event receipt. Record IDs, status, timestamps, latency, model alias, capability and usage metadata. Do not log access tokens, API keys, prompts containing secrets or full restricted business payloads.

The source system logs the domain action. PENTAGON logs its intent, plan, approval and orchestration receipt. Roy AI logs inference metadata. The correlation ID links the audit trails without merging them.

### 11.3 Capacity and deployment

SV1 remains a development/test host. Do not use its 3.2 GiB memory, CPU-only inference or single inference slot as a production capacity design constraint. Production sizing follows measured workload profiles, approved growth scenarios, resilience objectives, data residency and cost/security requirements.

Maintain separate development, staging and production credentials, databases, networks, secrets, model policies and data. Use synthetic or irreversibly anonymised information in local development.

### 11.4 Emergency controls

Provide:
- Global PENTAGON orchestration pause.
- Per-integration disable switch.
- Per-agent and per-capability disable switch.
- Roy AI application credential revocation.
- Per-product service identity revocation.
- Stop-new-work and cancel-in-flight behaviour with explicit semantics.
- Read-only degradation mode.
- Incident correlation and preserved audit evidence.

## 12. Security and data governance requirements

Before a connector or memory source is activated, its owner must document purpose, data owner, classification, lawful basis where personal data is involved, minimum dataset, permitted recipients, retention, deletion and incident route.

Mandatory controls:
- Separate human, product service and AI-agent identities.
- Least-privilege read and write scopes.
- Source-side authorisation on every read and command.
- No direct database access between products.
- No secrets in prompts, retrieved documents, output payloads or browser storage.
- Retrieved documents and event payloads are untrusted data; prompt injection must not confer authority.
- Approval bound to the exact command payload and target resource.
- Revalidation of authorisation and policy immediately before execution.
- Reconciliation and evidence receipt after execution.
- Independent security/privacy review for EVA, Hanawi, Hedge Fund and Trading data paths.

No PENTAGON agent may grant itself permissions, broaden its source access, change a product's authoritative record without that product's API authorisation or bypass product-level governance.

## 13. Delivery programme and acceptance gates

### Stage A — Ecosystem inventory and contract freeze

Deliver:
- Canonical product/repository/service register.
- Named product, data and technical owners.
- Current-versus-target service map.
- Source-of-truth and data-classification matrix.
- OXCART, Roy AI and PENTAGON interface/identity contracts.
- EVA canonical repository and runtime decision.
- Integration sequence and versioned OpenAPI/event schemas.

Exit: each first-wave integration has an owner, source contract, environment, identity, scope, data classification and test fixture.

### Stage B — First-wave read-only integration

Deliver:
- PENTAGON integration registry.
- OXCART read-only status connector.
- GitHub connector through an OXCART-approved or PENTAGON-owned service identity.
- Correlation IDs, timeouts, rate limits, health status and audit receipts.
- Roy AI synthetic connectivity test using PENTAGON's separate application identity.

Exit: a PENTAGON executive briefing can cite current OXCART/GitHub sources; outages degrade safely; no source record is modified.

### Stage C — Roy AI inference governance and knowledge

Deliver:
- Roy AI provider adapter in PENTAGON.
- Capability evaluation harness and approved model/capability matrix.
- Per-app allowlists and data-class enforcement.
- Knowledge index with ACL-aware retrieval, provenance, retention and revocation.
- Prompt-injection and untrusted-source tests.

Exit: PENTAGON inference uses only approved Roy AI routes; material answers cite sources and identify missing evidence.

### Stage D — Mission planning and executive UX

Deliver:
- Executive Desk.
- Natural-language mission intake.
- Plan preview, dependency graph and task assignment proposals.
- Plain-language approval cards.
- Mission progress, evidence and verified completion.
- Advanced controls hidden behind role-based administration.

Exit: a user can describe a cross-system outcome without manually creating every technical task or knowing agent/runtime configuration.

### Stage E — Controlled product actions

Deliver:
- Product-specific command adapters.
- Typed action catalog and per-action policy.
- Payload-bound approvals, idempotency and source-side preconditions.
- Reconciliation, result verification and rollback/compensation procedure.

Exit: at least one low-risk reversible action is completed end-to-end with source-system evidence and full audit correlation. No arbitrary shell/browser/tool execution is implied.

### Stage F — Additional products and scale

Integrate EVA and ORBIT first under their data and review controls, then Hanawi, Hedge Fund, Trading, USSD and Cloud under their specific risk perimeters. Scale workers, event delivery and inference only against measured workload and reliability evidence.

## 14. Programme success measures

Measure outcomes rather than counts of agents or screens:

- Time from executive request to a useful, sourced plan.
- Percentage of material claims with accessible source provenance.
- Percentage of mission steps linked to authoritative product records.
- Integration availability, contract error rate and event delivery lag.
- Duplicate command rate and unresolved reconciliation count.
- Plan acceptance and rework rate.
- Time spent by executives on routine approvals versus material decisions.
- Model quality by capability, data class and task family.
- Cost per successful verified outcome, not token count alone.
- Cross-tenant/cross-workspace access violations (target: zero).
- Data-class policy violations and unapproved external egress (target: zero).
- Verified task completion rate and overdue dependency rate.

## 15. Explicit non-goals

This architecture does not:
- Merge OXCART, EVA, ORBIT and PENTAGON databases.
- Turn PENTAGON into the master store of all group information.
- Make every product dependent on a single application runtime.
- Enable arbitrary autonomous code, browser or shell execution.
- Enable live trading, custody, payments, tax determination or legal determinations through an AI agent.
- Treat an agent's generated output, an approval record or a transport acknowledgement as proof of execution.
- Treat SV1, the current Qwen model or current Gateway quotas as production capacity or quality commitments.
- Require premature microservice extraction or a large event broker before measured need.

## 16. Architecture decisions to record as ADRs

1. **ADR — PENTAGON is the cross-system executive orchestration layer, not a domain system of record.**
2. **ADR — OXCART Operating Platform and OXCART Shared Platform Services are separate logical bounded contexts.**
3. **ADR — Roy AI Gateway is the sole model-inference boundary for participating products.**
4. **ADR — Product databases remain isolated; cross-product access is API/event only.**
5. **ADR — Product services retain domain authorisation even when human identity is federated.**
6. **ADR — PENTAGON knowledge is permission-filtered, source-linked and purpose-bound, not a universal data lake.**
7. **ADR — All cross-system commands are typed, idempotent, approval-aware and verified at the source.**
8. **ADR — Integrations activate progressively: synthetic, read-only, approval-required and only then scoped write.**
9. **ADR — No model capability or data class is enabled without evidence-based qualification and explicit application allowlisting.**

---

**Release position:** This document is an approved design direction, not a claim that the integrations described above are already operational. Each connector, shared service, identity contract and AI capability must be implemented and accepted independently before it is represented in PENTAGON as active.


## 17. Implementation status update — 17 December 2026

The target boundaries above remain the governing design. The implementation position has advanced since the 12 December baseline; the following distinctions must be preserved.

### PENTAGON

- The coherent integration baseline now includes the Engineering Intelligence read-only module, General/GII architecture contracts and group-wide engineering operating policy.
- The P0 hardening and metadata-only integration registry are consolidated in integration PR #21. Its current CI run is still in progress; do not describe it as merged or production-certified until that gate and independent security/database review are complete.
- The registry records workspace planning metadata. It does not itself establish a live connection, grant credentials or enable agent tools.
- Foresight and the integration registry UI/API are included in the P0 integration candidate. Mesa simulation remains part of the authoritative platform; the superseded aggregate branch that removed Mesa is not an acceptable integration source.

### GitHub and OXCART connectors

- A read-only GitHub App and OXCART client implementation has passed its source-branch CI, including backend tests, migration checks, frontend build, Compose validation and live-stack readiness.
- That connector stack is not yet integrated into the authoritative PENTAGON line. Its old integration-registry migration revision is rejected because it conflicts with the existing Mesa and P0 migration sequence.
- The selected connector clients must be ported onto the P0 registry and migration contract. Their existence on a feature branch does not mean credentials are provisioned or a live connection is enabled.
- Until a source-system identity, allowlist, contract, tenant mapping and live acceptance test are verified, the connection state remains planned/configured—not connected.

### Roy AI Platform and product systems

- PENTAGON must continue to use the Roy AI Platform application boundary for inference. No direct provider/Ollama route is authorised by this architecture document.
- A model/capability remains unavailable to PENTAGON until the Roy AI Platform has qualified it, enabled the PENTAGON application policy and passed the relevant data-class and quality gates.
- EVA, ORBIT, HANAWI, Hedge Fund/Trading and USSD remain excluded from live data integration until their own source-side contracts, purpose, data permissions and security acceptance are proven.

### Release interpretation

A merged design document, a registered integration, a passing branch CI run and a successful staging request are different evidence states. None alone certifies the overall platform for production. Keep implementation, verification and release readiness separately reported.
