# PENTAGON — Universal Agent Interoperability Contract v1

**Status:** Version 1 target contract for implementation  
**Consumer:** PENTAGON / General  
**Producers:** BLACKBIRD, JOMO, EVA, OXCART, CEEYU, ORBIT and future application owners  
**Protocol profile:** A2A 1.0.0 + PENTAGON governance extensions; CloudEvents 1.0.2 event envelope  
**Related architecture:** `docs/architecture/UNIVERSAL_AGENT_ORCHESTRATION_ARCHITECTURE.md`

## 1. Purpose and conformance

This contract allows an independently developed application agent to be discovered and tasked by PENTAGON without sharing its codebase, runtime, database, model provider or internal memory.

The application remains responsible for the agent and for its domain actions. PENTAGON remains responsible for mission authority, dispatch policy, approval, orchestration and outcome reconciliation.

A conforming integration MUST:

- Publish a versioned A2A Agent Card over an approved HTTPS endpoint or approved private service network.
- Register the agent through an authenticated owner-application identity.
- Provide a PENTAGON registration record that binds the A2A card to an approved application, environment, workspace mapping, data classification and evaluation state.
- Declare typed input/output schemas and supported task types.
- Authenticate each remote task request and validate its audience, issuer, actor, delegated scopes and expiry.
- Enforce idempotency, deadline, cancellation and structured task-state reporting.
- Return machine-readable errors and trace/correlation references.
- Keep source-system authorisation authoritative.
- Pass positive and negative conformance tests before activation.

A protocol card, successful health check or registry entry alone is not evidence of a verified or authorised connection.

## 2. Protocol profile

### 2.1 A2A — remote agent interaction

Use A2A 1.0.0 as the primary remote-agent task protocol. Use the standard Agent Card and task/message/artifact lifecycle. Preserve compatibility with A2A-defined task states; map them into the PENTAGON state machine rather than redefining the protocol.

PENTAGON-specific metadata is an application extension and MUST NOT change the meaning of standard A2A fields.

The A2A endpoint is application-owned. PENTAGON must not execute the remote agent's internal tools itself or assume it can inspect the remote agent's prompts, memory or execution framework.

### 2.2 MCP — explicitly granted tools/resources

MCP is optional and separate from A2A. It may expose a source product's deterministic tools and resources. Each tool grant is an independently governed permission with a name, schema, data classification, side-effect class, source-system owner and approval requirement.

PENTAGON must not grant an MCP tool merely because an agent declares it as a capability. No default shell, browser, filesystem, database or unrestricted network tool.

### 2.3 OpenAPI and CloudEvents

Product business APIs MUST be described through versioned OpenAPI contracts. Cross-system event notifications SHOULD use CloudEvents 1.0.2 with the PENTAGON extension attributes below.

The protocol versions used by each connection are pinned in the PENTAGON registry. Unknown major versions fail closed; a version upgrade requires compatibility tests.

## 3. Registration record

The following is the PENTAGON registration record, not a replacement for the standard A2A Agent Card.

Example:

```json
{
  "schemaVersion": "pentagon.agent-registration.v1",
  "agentId": "urn:roy-ai:blackbird:research:issuer-analysis",
  "ownerApplication": "BLACKBIRD",
  "ownerOrganisation": "roy-ai-group",
  "environment": "staging",
  "agentVersion": "1.2.0",
  "agentCardUri": "https://agents.blackbird.example/.well-known/agent-card.json",
  "agentCardDigest": "sha256:REPLACE_WITH_VERIFIED_DIGEST",
  "protocol": {
    "name": "a2a",
    "version": "1.0.0"
  },
  "capabilities": [
    {
      "capabilityId": "blackbird.issuer-analysis",
      "taskType": "issuer.analysis",
      "inputSchema": "https://agents.blackbird.example/schemas/issuer-analysis-input.v1.json",
      "outputSchema": "https://agents.blackbird.example/schemas/issuer-analysis-output.v1.json",
      "dataClasses": ["public", "internal"],
      "autonomy": "L1",
      "sideEffectClass": "none",
      "requiredScopes": ["blackbird.research.read"],
      "maxDurationSeconds": 600,
      "maxConcurrentRuns": 3,
      "maxOutputBytes": 65536
    }
  ],
  "evaluation": {
    "profile": "investment-research-advisory-v1",
    "state": "pending",
    "evidenceRef": null,
    "expiresAt": null
  },
  "operations": {
    "healthEndpoint": "https://agents.blackbird.example/health",
    "availability": "unknown"
  },
  "ownership": {
    "technicalOwner": "blackbird-platform",
    "businessOwner": "blackbird-research",
    "escalation": "blackbird-on-call"
  }
}
```

Example identifiers and domains are illustrative. The manifest MUST NOT contain passwords, bearer tokens, private keys, secret values, private prompts, client data or database connection strings.

Registration state is managed by PENTAGON and is separate from provider availability:

`discovered -> pending_review -> verified -> enabled -> suspended | revoked | retired`

The registry must retain the immutable card digest and the evaluation, policy and identity snapshots used for each run. Updating the card creates a new version and requires revalidation.

## 4. Capability contract

Each capability must declare:

| Field | Requirement |
|---|---|
| capabilityId | Stable, namespaced capability identifier |
| taskType | Versioned task family |
| inputSchema | Versioned JSON Schema URI and digest |
| outputSchema | Versioned JSON Schema URI and digest |
| dataClasses | Explicit allowed classifications |
| autonomy | L0, L1, L2 or L3 |
| sideEffectClass | none, internal_mutation, external_commitment or financial_execution |
| requiredScopes | Source-product scopes required to accept the task |
| maxDurationSeconds | Hard execution deadline |
| maxConcurrentRuns | Per-agent/tenant concurrency ceiling |
| maxOutputBytes | Bounded result/artifact size |
| evaluationProfile | Task-family and data-class qualification evidence |

A capability cannot be enabled if its evaluation is expired, its owner is unknown, its required scopes cannot be mapped, or its data class exceeds the approved boundary.

Autonomy is per capability, not an attribute that an agent can elevate at runtime.

## 5. PENTAGON task submission envelope

PENTAGON MUST create and persist a mission/task record before dispatch. The outbound A2A request carries only the data needed for that task. Sensitive source material should be referenced through an authorised source API or short-lived evidence link rather than copied into a broad prompt.

PENTAGON extension envelope (carried in an A2A message data part or an agreed protocol extension):

```json
{
  "schemaVersion": "pentagon.agent-task.v1",
  "missionId": "uuid",
  "taskId": "uuid",
  "dispatchId": "uuid",
  "capabilityId": "blackbird.issuer-analysis",
  "capabilityVersion": "1",
  "agentId": "urn:roy-ai:blackbird:research:issuer-analysis",
  "agentVersion": "1.2.0",
  "workspaceRef": "opaque-source-bound-reference",
  "purpose": "approved_internal_research",
  "dataClassification": "internal",
  "requester": {
    "principalType": "human",
    "principalRef": "opaque-human-reference"
  },
  "delegation": {
    "approvalRef": "opaque-approval-reference",
    "policyVersion": "policy-version",
    "payloadDigest": "sha256:...",
    "delegatedScopes": ["blackbird.research.read"],
    "audience": "blackbird-agent-runtime"
  },
  "input": {
    "evidenceRefs": ["opaque-authorised-evidence-reference"],
    "parameters": {}
  },
  "contracts": {
    "inputSchemaDigest": "sha256:...",
    "outputSchemaDigest": "sha256:..."
  },
  "idempotencyKey": "mission-task-version-attempt",
  "correlationId": "uuid",
  "deadline": "2026-12-19T12:00:00Z",
  "budget": {
    "maxTokens": 12000,
    "maxCostUsd": null
  }
}
```

This extension envelope is illustrative. Its schema, field names, bounds and transport mapping must be finalised in code and the published OpenAPI/JSON Schema artefacts before production conformance.

The receiving application MUST NOT trust `workspaceRef`, `requester`, `delegatedScopes`, `approvalRef` or `dataClassification` merely because they appear in the message body. It MUST validate cryptographic identity and the authoritative delegated token/approval against its own mapping and policy.

## 6. Task state and acceptance receipt

The remote agent responds using the standard A2A task model. PENTAGON maps remote states into its own mission/task state machine.

PENTAGON platform states:

- `ready`: plan, policy and required approval passed.
- `dispatching`: outbox dispatcher is delivering an idempotent request.
- `submitted`: remote agent has returned a valid acceptance receipt and remote task ID.
- `working`: remote execution has begun.
- `input_required` / `auth_required`: task is paused; no automatic policy escalation.
- `result_received`: result/artifact metadata has arrived.
- `verifying`: PENTAGON or a qualified verifier is checking schema, provenance and acceptance criteria.
- `succeeded`: verified result accepted.
- `failed`, `cancelled`, `timed_out`, `rejected`, `suspended`: explicit failure/terminal states.
- `compensation_required`: a source action may have occurred and requires reconciliation.

An HTTP 202 or A2A task submission is acceptance into a remote lifecycle, not evidence of completion.

The acceptance receipt must contain the remote task ID, agent ID/version, accepted contract version, status, correlation ID, accepted input digest and timestamp. PENTAGON rejects receipts that do not match the outstanding dispatch, expected agent or digest.

## 7. Event envelope

Use CloudEvents 1.0.2 for asynchronous event delivery. PENTAGON extensions:

| Extension | Meaning |
|---|---|
| missionid | PENTAGON mission UUID |
| taskid | PENTAGON task UUID |
| dispatchid | Specific delivery attempt identity |
| remoteid | Source application's remote task/run identifier |
| workspace | Source-derived, opaque workspace reference |
| actor | Authenticated producer workload identity |
| sequence | Monotonic sequence within the source task, when supported |
| schemaver | Version of the domain payload schema |
| correlationid | End-to-end trace identifier |

Example:

```json
{
  "specversion": "1.0",
  "id": "event-uuid",
  "source": "urn:roy-ai:blackbird:agent-runtime",
  "type": "roy.agent.task.state.v1",
  "subject": "remote-task/remote-uuid",
  "time": "2026-12-19T10:30:00Z",
  "datacontenttype": "application/json",
  "missionid": "mission-uuid",
  "taskid": "task-uuid",
  "dispatchid": "dispatch-uuid",
  "remoteid": "remote-uuid",
  "correlationid": "correlation-uuid",
  "schemaver": "1.0",
  "data": {
    "state": "working",
    "progress": null,
    "resultDigest": null
  }
}
```

Consumers MUST authenticate the producer, validate the source-to-agent binding, enforce tenant/workspace scope, reject unknown or prohibited data classes, deduplicate by event ID and handle out-of-order delivery. Payloads must not include secrets or unnecessary domain records.

## 8. Authentication and delegated authority

Each source application issues or accepts workload identities according to its own trust configuration. The target profile is:

- OIDC workload federation or a separately registered machine identity per application/agent.
- OAuth token exchange (RFC 8693) where supported to issue a narrowly scoped, delegated token for the receiving audience.
- Short token lifetime, with mTLS or DPoP sender-constraining where supported.
- Explicit issuer, audience, expiry, subject, actor, scopes and source-tenant mapping.
- Immediate revocation/suspension at the source system and at PENTAGON's registry.
- No user access token forwarding, no shared superuser key and no secret in an A2A card or task body.

Where a product cannot support this profile, it remains read-only or non-integrated until an approved adapter provides an equivalent, reviewed security boundary. A long-lived static API key is not an acceptable shortcut for production agent delegation.

## 9. Tool and side-effect grants

Every tool or source-system operation is separately registered and authorised.

A tool grant records:

- Tool identifier and version.
- Source application and owner.
- Read/write scope and data class.
- Input schema and output schema.
- Side-effect class and idempotency behaviour.
- Approval threshold and approver roles.
- Per-run budget, timeout and rate limit.
- Audit event type and result receipt requirements.

The default grant set is empty. Agent capabilities do not imply MCP tools. A tool call cannot create a broader grant than the current task's approved scope. L3 operations require the source system's own approval and execution controls even when PENTAGON has approved the mission.

## 10. Failure and error semantics

Use stable error codes, including:

- `agent_not_registered`
- `agent_version_not_enabled`
- `agent_card_digest_mismatch`
- `capability_not_qualified`
- `data_class_not_permitted`
- `workspace_mapping_missing`
- `delegation_invalid`
- `delegation_expired`
- `approval_missing_or_expired`
- `payload_digest_mismatch`
- `idempotency_conflict`
- `remote_endpoint_unavailable`
- `remote_task_not_found`
- `result_schema_invalid`
- `result_provenance_incomplete`
- `budget_exceeded`
- `deadline_exceeded`
- `cancellation_unconfirmed`
- `source_authorisation_denied`

Errors must not disclose the existence of another tenant's agent, task, evidence or approval. A timeout after a source mutation is an unknown outcome requiring a status lookup and reconciliation, not a blind retry.

## 11. Conformance test suite

Every application adapter must pass:

**Discovery**
- Valid A2A Agent Card is fetched and digest pinned.
- Unknown major protocol version is rejected.
- Endpoint outside the approved origin/network allowlist is rejected.
- Card change causes revalidation and a new agent version.

**Identity and scope**
- Valid service identity and matching audience succeed.
- Wrong issuer, audience, actor, expiry, signature or scope fails.
- Wrong tenant/workspace mapping fails without leaking resource existence.
- Revoked identity and suspended agent stop new dispatches.

**Execution**
- Valid task is accepted with the correct remote task ID.
- Duplicate task submission with the same key and digest is idempotent.
- Reuse of the same key with a different digest returns conflict.
- Expired approval, stale policy or changed payload prevents dispatch.
- Cancellation, deadline, retry and worker restart are reconciled.
- Unauthorised tool and L3 operations are rejected by the source system.

**Results and events**
- Invalid output schema, oversized output and missing provenance are rejected.
- Duplicate event delivery does not duplicate state transitions.
- Event sequence gaps are detected where sequence is supported.
- Stale, forged or cross-tenant callbacks fail.
- Source-system action receipts are independently verified.

**Operations**
- Rate limits, concurrency, token/cost budgets and timeouts are enforced.
- Circuit breaker prevents repeated calls during upstream outage.
- Every mission can be reconstructed from correlated audit records.

No agent may be marked `verified` or `enabled` until mandatory tests pass in staging and the integration owner accepts the evidence.
