# PENTAGON — Universal Agent Orchestration Architecture

**Status:** Approved engineering direction; implementation not yet complete  
**Applies to:** PENTAGON, BLACKBIRD, JOMO, EVA, OXCART, CEEYU, ORBIT and future applications  
**Owner:** Roy AI Group  
**Authority:** PENTAGON owns cross-application orchestration and its governance; each product retains its own data and action authority.

## 1. Executive decision

PENTAGON is to become the **universal, federated AI orchestration and governance control plane** for Roy AI Group.

PENTAGON must be able to discover, qualify, authorise, delegate work to, monitor and reconcile agents that are developed and operated independently by other applications. An agent does not need to be written in PENTAGON, use the same framework, share its runtime or expose its internal memory.

PENTAGON is **not** the universal execution host, a replacement for the products' domain systems, a shared database, a global credential broker or an unrestricted tool server.

The governing separation is:

- **PENTAGON:** user intent, missions, plans, agent discovery, dispatch, policy, approval, orchestration state, cross-system correlation, audit and outcome verification.
- **Application owners:** agent implementation, runtime availability, agent-specific evaluation, domain permissions, source-of-truth records and consequential business actions.
- **Roy AI Platform:** model/provider registry, capability qualification, model routing, inference egress policy, provider quotas and inference telemetry.
- **Roy AI Gateway:** authenticated model inference transport. PENTAGON and product agents must not bypass it with direct provider calls.
- **Human decision-makers:** retain authority for consequential actions under the applicable organisation, product and workspace policies.

A PENTAGON approval to coordinate a task is not a grant to change a source-system record. A registered agent is not automatically authorised to execute. A model response is not proof that work occurred.

## 2. Architecture principles

1. **Federated execution, central governance.** Agent processes remain with their owning application. PENTAGON coordinates through explicit contracts.
2. **Source ownership is preserved.** BLACKBIRD owns its investment records; JOMO owns its product records; EVA owns wealth and household records; OXCART owns its operating records; other products retain their own authoritative data.
3. **No cross-product database coupling.** Use versioned APIs, events and agent task contracts. Never share database credentials or query another product's tables.
4. **Explicit workload identity.** Every application and agent has a distinct, revocable machine identity, audience and scope. No universal group API key.
5. **Policy is evaluated at execution time.** The dispatch-time decision is not sufficient. The source product revalidates its own permissions when it accepts and performs an operation.
6. **Deny by default.** Unknown agents, capabilities, protocol versions, data classes, source mappings or policy states are not eligible for execution.
7. **Evidence before claims.** Agent output is untrusted. Material claims retain source provenance, retrieval time, version and validation state.
8. **Durable and idempotent orchestration.** Retries, duplicate events, process restarts, cancellation and partial failure must not create duplicate business actions.
9. **Bounded autonomy.** L0 observe, L1 recommend, L2 bounded internal execution and L3 consequential action are distinct permission classes.
10. **Provider neutrality.** PENTAGON selects qualified capability aliases; Roy AI Platform determines eligible model/provider routes.

## 3. Protocol architecture

Use established standards for their intended purposes rather than inventing one proprietary wire protocol for every interaction.

| Concern | Standard or contract | PENTAGON use |
|---|---|---|
| Agent-to-agent discovery and task delegation | Agent2Agent (A2A) Protocol 1.0.0 | Primary remote-agent interaction profile: agent cards, task submission, task status, artifacts and asynchronous work |
| Tools and resource interfaces | Model Context Protocol (MCP) | Optional interface to explicitly granted tools/resources; not the agent registry or mission orchestration protocol |
| Product service APIs | OpenAPI 3.2.1 | Versioned source-system contracts, service clients and generated contract tests |
| Cross-system events | CloudEvents 1.0.2 | Common event envelope and correlation metadata; transport may initially be an outbox plus HTTPS delivery |
| Workload identity and delegation | OIDC/OAuth 2.0 with RFC 8693 token exchange; mTLS or DPoP where supported | Short-lived, audience-bound, least-privilege delegated credentials |

A2A standardises communication and delegated task lifecycle between independently implemented agents. It does **not** grant the caller authority to access the remote agent's data or tools. PENTAGON must enforce its policy and the receiving product must independently enforce its own.

MCP exposes tools and resources to clients. A tool being discoverable through MCP does not make it approved for every agent or mission. PENTAGON must maintain explicit tool grants and must not expose unrestricted shell, filesystem, browser or database access as a default capability.

OpenAPI remains the preferred contract for product-owned business APIs. CloudEvents is the event envelope, not the queue or broker choice.

## 4. Logical topology

```text
                       ROY AI GROUP
                 Portfolio authority and governance
                              |
                              v
                   PENTAGON / GENERAL
       Intent -> Mission -> Plan -> Policy -> Approval
              Agent discovery and capability routing
            Dispatch -> Observe -> Verify -> Reconcile
                              |
                   Federated Agent Gateway
          Registry | Identity | Policy | Task Router
             Outbox | Events | Audit | Telemetry
                              |
        +---------------------+---------------------+
        |                     |                     |
        v                     v                     v
    BLACKBIRD               JOMO                  EVA
  investment agents     domain agents       wealth agents
        |                     |                     |
   own runtime            own runtime            own runtime
        +---------------------+---------------------+
                              |
              +---------------+----------------+
              |                                |
              v                                v
           OXCART                         CEEYU / ORBIT
       engineering agents                intelligence agents

       Roy AI Platform / Gateway (shared inference boundary)
       Model qualification | capability aliases | provider policy
```

This is a logical topology, not a mandate to split the current PENTAGON modular monolith into microservices. Begin with cohesive modules and an outbox-backed dispatcher. Extract services only when measured throughput, isolation or reliability requirements justify it.

## 5. Agent identity, registry and discovery

### 5.1 Separate the agent card from the registration record

Each application publishes an A2A Agent Card for its agent endpoint and supported skills. PENTAGON maintains a separate, workspace-scoped registration record that binds the card to a reviewed application identity, source-system mapping, data classification, evaluation snapshot and policy status.

The card is a capability description, not an authorisation grant. PENTAGON must not treat self-declared skills, security schemes or endpoint URLs as trusted evidence.

### 5.2 Required registry dimensions

Every registered agent version must record:

- Immutable agent ID, owning application, owning organisation, environment and agent version.
- Agent Card URI and content digest; approved endpoint origin and protocol version.
- Declared capabilities/skills with typed input and output schemas.
- Supported task families, modalities and response formats.
- Supported data classifications and explicit prohibited data classes.
- Autonomy level and side-effect class for each capability.
- Required source-system scopes and any tool/MCP grants.
- Evaluation profile, qualification decision, evaluator version and validity/expiry.
- Execution deadline, concurrency ceiling, retry policy and cost/token ceiling.
- Health/availability state, last verified time and circuit-breaker state.
- Responsible technical owner, business owner and escalation route.
- Registration, approval, suspension, revocation and audit history.

An agent version and capability contract are immutable once activated. A change creates a new version and requires contract validation and requalification where the change affects behaviour, data access or authority.

### 5.3 Registration lifecycle

`discovered -> pending_review -> verified -> enabled -> suspended | revoked | retired`

Registration requires an authenticated owner-application identity. Verification requires an approved endpoint origin, a valid Agent Card, schema compatibility, an identity binding, an owner, a declared data class and a completed security/qualification review. Only an authorised PENTAGON governance principal can enable the record.

Health checks may update availability, not permission. A healthy endpoint is not necessarily authorised.

### 5.4 Discovery rules

Agent discovery is scoped by the active PENTAGON organisation/workspace, purpose, data classification, capability, autonomy, evaluation validity and source-system mapping. Discovery must return only eligible candidates; it must not expose agents or skills from another workspace.

PENTAGON must not dynamically call arbitrary URLs from an agent card or user prompt. Endpoint domains are verified and allowlisted, DNS/IP resolution is constrained, redirects are disabled or tightly controlled, and outbound network policy prevents SSRF and private-network probing.

## 6. Federated authority and identity

The effective authority for an operation is the intersection of:

1. The initiating human's current authority in PENTAGON.
2. The mission's active organisation and workspace.
3. The PENTAGON policy decision and any required approval.
4. The registered application and agent identity.
5. The capability's permitted scopes and autonomy level.
6. The explicit source-system mapping and data-purpose grant.
7. The source product's current authorisation and domain rules.

Any denial or missing authority at a layer blocks the operation.

Use a distinct machine identity for every application integration and an independently attributable workload identity for each agent where the platform supports it. Credentials must be short-lived and audience-bound. Prefer OIDC workload federation and OAuth token exchange (RFC 8693) for explicit delegation; use mTLS or DPoP sender-constrained tokens where supported by the participating systems.

Delegation must carry the original actor and the acting workload as distinct identities. An agent must never impersonate a human by copying a human bearer token. The receiving product must verify issuer, audience, expiry, subject, actor/delegation chain, tenant mapping, purpose and scopes.

PENTAGON cannot elevate a source product's permissions. A PENTAGON approval reference authorises only the precise, payload-hash-bound operation described in that approval, and the source product can still reject it.

## 7. Mission and remote-task lifecycle

PENTAGON owns the mission and orchestration state. The remote application owns its local execution record and the agent runtime.

Recommended PENTAGON mission/task lifecycle:

`draft -> planned -> awaiting_policy -> awaiting_approval -> ready -> dispatching -> submitted -> working -> input_required | auth_required -> result_received -> verifying -> succeeded`

Terminal or exception states include `failed`, `cancelled`, `timed_out`, `rejected`, `suspended` and `compensation_required`.

Important controls:

- Every mission, task, dispatch attempt and remote task ID has a stable identifier.
- A dispatch includes an idempotency key, payload digest, contract version, deadline, correlation ID and approved capability snapshot.
- The dispatcher writes an outbox record in the same database transaction as the task admission decision.
- Dispatch retries reuse the same idempotency key. Reusing a key with a different payload is a hard conflict.
- The remote agent returns an acceptance receipt before PENTAGON reports the task as submitted.
- PENTAGON records remote task state and events without assuming the remote state is identical to PENTAGON's state machine.
- Completion is not success until the result is schema-valid, policy-consistent and independently checked against its acceptance criteria.
- A task reporting success does not automatically complete the business objective.
- Cancellation is a request propagated to the remote runtime. PENTAGON records whether cancellation was acknowledged and whether work had already produced an irreversible effect.
- A lost callback is reconciled through authenticated polling/status retrieval. Unknown outcomes are not silently reported as success.

The first delivery should use PostgreSQL transactional outbox and a bounded dispatcher/worker. Do not introduce Kafka, NATS or another broker until observed throughput, fan-out, replay or availability needs justify the operating cost.

## 8. Event, provenance and audit model

Use CloudEvents 1.0.2 as the common event envelope. Required event attributes include:

- `id`, `source`, `specversion`, `type`, `subject`, `time`.
- `datacontenttype` and a versioned payload schema.
- PENTAGON correlation, causation, mission, task and dispatch references.
- Source application, source record reference and source version.
- Source-derived tenant/workspace reference and data classification.
- Producer workload identity and validation status.

Consumers must be idempotent and accept at-least-once delivery. Ordering is guaranteed only where the event contract explicitly defines it. Detect sequence gaps and allow authorised replay.

Do not copy entire product databases, client records, prompts or secrets into PENTAGON. Store minimum necessary data, immutable evidence references, content hashes and provenance. Sensitive evidence remains in its source application unless a separately approved data-transfer purpose requires a minimised snapshot.

Audit must link the original human, PENTAGON policy decision, application workload, agent version, model capability alias, approval reference, source-system operation, remote task ID, result digest and final verification.

## 9. General and model orchestration

General is PENTAGON's executive Chief of Staff and mission orchestrator. The General AI Cabinet can convene specialist roles for independent analysis, challenge, assurance and synthesis. It must not become an autonomous corporate decision-maker.

The authoritative model control plane is Roy AI Platform:

- PENTAGON requests qualified capability aliases through its own application identity.
- Roy AI Platform controls model/provider qualification, routing, quotas, policy and egress.
- PENTAGON validates the result, preserves dissent and applies business context.
- The product system owns data and business actions.
- No direct Ollama, OpenAI, Anthropic, Gemini, Grok, DeepSeek or other provider call from a PENTAGON feature or worker is permitted in the target architecture.

The currently documented PENTAGON Ollama advisory worker is a transitional implementation and must not be treated as the target inference path. Keep it isolated and disabled for production workflows until it is migrated behind the Roy AI Gateway and the applicable capability has been qualified for the data class and task.

A GII qualification result is not permission to use tools or modify business data. Model eligibility, agent eligibility and execution authority are three separate decisions.

## 10. Security and failure controls

Mandatory controls before enabling remote execution:

- Registry verification and endpoint allowlisting; no arbitrary callback or user-provided URL.
- Short-lived per-application and per-agent workload identity; no shared long-lived tokens.
- Audience, issuer, actor, scope and tenant mapping checks at each receiving system.
- Approval-bound payload digest and revalidation at dispatch and completion.
- Replay protection, idempotency, bounded retries and hard deadlines.
- Per-agent concurrency, memory, CPU, token and monetary budget enforcement.
- Egress allowlisting, SSRF defence and per-run execution isolation appropriate to the tool class.
- Secrets are injected only into the authorised runtime and are never placed in prompts, events, audit payloads or frontend code.
- Prompt-injection and untrusted-artifact handling; agent output cannot change its own policy or permissions.
- Circuit breakers and kill switches for an agent, application connector, capability, provider or entire dispatch plane.
- Append-only audit, correlated traces, operational alerts and tested recovery.
- Independent threat model and penetration testing before production execution.

For arbitrary code, shell, browser automation or untrusted plugins, process-level isolation inside a shared container is insufficient. Use a separately constrained OCI/VM execution backend with enforceable filesystem and network boundaries. Until then, such capabilities remain unavailable.

## 11. Deployment modes

| Mode | Permitted use | Explicit restrictions |
|---|---|---|
| Local development | Synthetic agents, mock endpoints and local test identity | No live client data or production credentials |
| Integration staging | Approved read-only connectors and synthetic/internal test records | No production write grants; audited test service identities only |
| Controlled production control plane | Mission capture, registry, observation, read-only evidence and approval workflows | Remote execution and consequential operations remain disabled unless separately accepted |
| Production delegated execution | Only qualified, allowlisted agents and exact L0–L2 grants | Per-task policy, budget, source authorisation, audit and kill switch |
| Consequential operations | Product-native approved commands (L3) | Explicit human approval and the source system's own authorisation; no blanket delegation |

Production deployment of the control-plane foundation is a separate gate from claiming universal orchestration. Do not advertise the platform as universally integrated until the cross-application conformance tests have passed for the target applications.

## 12. Architecture acceptance criteria

The target is not met until:

1. BLACKBIRD, JOMO, EVA and OXCART can independently publish a versioned agent card/manifest without importing PENTAGON application internals.
2. PENTAGON can discover an agent by capability and workspace without trusting self-declared authority.
3. Cross-application workload identity and audience-bound delegation pass positive and negative tests.
4. A remote task can be submitted, accepted, monitored, cancelled, reconciled and verified through the standard protocol.
5. Duplicate dispatches/events do not duplicate remote work or source-system mutations.
6. Tenant/workspace mismatch, revoked credentials, expired approval, invalid signature, stale manifest, unknown contract version and unapproved tool scope all fail closed.
7. An agent cannot access data or invoke an operation outside its own source product's permission boundary.
8. General can plan across agents, retain dissent and submit an approval-bound plan without executing unauthorised actions.
9. Roy AI Gateway is the sole inference route for PENTAGON-initiated model calls.
10. Audit reconstruction links human, mission, policy, identity, agent, model capability, source operation and verified outcome.
11. Load, outage, recovery, backup/restore, security and penetration-test gates pass.

## 13. Standards references

- A2A Protocol 1.0.0: https://github.com/a2aproject/A2A/blob/main/docs/specification.md
- MCP specification: https://modelcontextprotocol.io/specification/2026-07-28
- OpenAPI 3.2.1: https://spec.openapis.org/oas/v3.2
- CloudEvents 1.0.2: https://github.com/cloudevents/spec
- OAuth 2.0 Token Exchange, RFC 8693: https://www.rfc-editor.org/rfc/rfc8693
- OAuth 2.0 Security Best Current Practice, RFC 9700: https://www.rfc-editor.org/rfc/rfc9700
- SPIFFE/SPIRE workload identity: https://spiffe.io/docs/latest/

## 14. Current implementation boundary

This document is an architecture decision for subsequent implementation; it does not claim that these capabilities already exist in PENTAGON. The current RC codebase has a useful identity, policy, approval and internal run-control foundation, but the existing worker remains text-only and advisory. The first cross-application connectors are read-only evidence clients, with credentials and live connections not yet provisioned.

Do not enable arbitrary tool execution, external agent dispatch, live financial actions or live client-data access merely because this target architecture has been approved. Each implementation increment must add code, migrations, tests and operational evidence before its feature is enabled.
