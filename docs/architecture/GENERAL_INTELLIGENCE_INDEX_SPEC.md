# General / PENTAGON — GII Integration Contract

**Status:** Proposed integration contract  
**Consumer:** PENTAGON / General  
**Authoritative GII service:** Roy AI Platform  
**Inference boundary:** Roy AI Gateway  
**Related specification:** `MsoliRoy/roy-ai-platform/docs/GENERAL_INTELLIGENCE_INDEX.md`

## 1. Purpose

General uses the General Intelligence Index (GII) to select and coordinate qualified model capabilities for executive and group-wide tasks. GII is not implemented as a second model registry or provider gateway inside PENTAGON.

The authoritative separation is:

| System | Owns |
|---|---|
| Roy AI Platform | Model/provider registry, capability definitions, qualification evidence, scoring, model routing, provider policy, data-class egress, quotas and inference telemetry |
| PENTAGON / General | User intent, mission planning, task decomposition, business context, specialist-agent coordination, source-system evidence, domain validation, approvals and executive synthesis |
| Product systems | Their own authoritative records, domain permissions and business actions |

PENTAGON must not call Ollama, OpenAI, Anthropic, Gemini, Grok, DeepSeek or other model providers directly. It must use the Roy AI Gateway through PENTAGON's dedicated application identity and only request capability aliases that the Gateway has explicitly enabled for PENTAGON.

## 2. Hybrid interaction model

General selects the orchestration pattern, while Roy AI enforces model and capability eligibility.

1. General classifies the task family, purpose, data classification, consequence and output contract.
2. PENTAGON submits the inference request through its authenticated Roy AI application connection.
3. Roy AI checks the PENTAGON application policy, capability qualification, exact model profile, provider allowlist, data class, quotas and operational status.
4. For a specialist task, the Gateway routes to one eligible model profile.
5. For an ensemble or adversarial review, the Gateway may coordinate independent first-pass profiles and a separate critic/verifier stage, subject to its approved capability contract and budgets.
6. Roy AI returns a structured response containing the request/correlation ID, capability and model metadata permitted for the client, result, usage metadata, qualification/policy version and any escalation state.
7. General validates source evidence and domain-specific constraints, preserves dissent and uncertainty, and prepares the executive synthesis.
8. Consequential action remains governed by PENTAGON policy, payload-bound approval and the source product's own authorisation. A model response is not permission to act.

## 3. Required request contract

The PENTAGON adapter should supply:
- approved capability alias (not an arbitrary provider/model ID);
- task family and purpose;
- data classification from the trusted PENTAGON context;
- bounded messages/context;
- expected output schema/version;
- correlation ID and idempotency key where supported;
- requested mode only from the capability's allowed modes;
- explicit deadline and token budget within application policy.

The client must not be able to raise its own data classification, choose an unapproved provider, override model qualification, alter provider policy or request unrestricted tool access.

## 4. Required response contract

General should receive, at minimum:
- request/correlation ID;
- selected capability alias and approved model profile metadata;
- structured result and schema version;
- usage and latency metadata;
- evaluation/qualification snapshot identifier or version where exposed;
- limitations, uncertainty and abstention/escalation state;
- independent assessment findings and unresolved disagreement when ensemble mode is used.

The Gateway must not disclose provider secrets, internal network details, private benchmark cases, gold answers or restricted evaluation artefacts.

## 5. Governance requirements

- PENTAGON uses only its own application credential, stored server-side.
- PENTAGON must not use a user-provided credential or another product's application identity.
- Capability access remains disabled until Roy AI records evaluation, qualification, allowlisting and explicit enablement for PENTAGON.
- Current public-only external processing remains the default; no confidential/restricted PENTAGON data is sent to external providers without explicit approval and enforceable controls.
- The current Gateway's caller-attested data-class header is not DLP. PENTAGON must classify/minimise its content and the Gateway must retain its own egress policy.
- Provider outages must return an explicit failure or use only a pre-approved fallback; no silent provider substitution.
- PENTAGON's worker execution boundary remains advisory-only. GII qualification does not grant shell, browser, tools, secrets or external side effects.
- All requests and results must be traceable across PENTAGON, Roy AI and source products using correlation IDs, without duplicating sensitive payloads in logs.

## 6. Integration acceptance

Before PENTAGON uses GII beyond synthetic testing:
- Roy AI has an approved PENTAGON application policy and a qualified capability/model/data-class combination.
- Gateway endpoint, TLS/VPN boundary, credential delivery and rotation are verified.
- Contract tests cover valid requests, unsupported capabilities, data-class denial, quota exhaustion, provider timeout, malformed output and credential rejection.
- PENTAGON tests ensure browser clients cannot access the application secret or call the Gateway directly.
- Cross-system tracing and usage reconciliation are verified.
- A human review and rollback path exists.
- The integration is explicitly activated by the responsible platform owners.

**Current status:** design contract only. The existing Gateway's legacy Qwen model is not qualified for general reasoning or sensitive data. No production inference approval is implied.
