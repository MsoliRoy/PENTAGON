# General AI Cabinet — API and Domain Contract

**Status:** Proposed v1 contract for implementation  
**Base path:** `/api/v1/cabinet`  
**Authority:** PENTAGON authenticated workspace context and policy engine

This contract extends existing PENTAGON identity, workspace RBAC, append-only audit, policy, approval and agent-run control planes. It must not create parallel approval or worker authority.

## 1. Domain resources

### Meeting
- `id`: UUID
- `organisation_id`, `workspace_id`: derived from authenticated active context, never trusted from request body
- `title`, `decision_question`, `purpose`
- `status`: draft, scheduled, convened, briefing, independent_positions, challenge, synthesis, resolution_pending, approved, rejected, deferred, closed, cancelled, blocked
- `data_classification`: trusted server-side enum
- `consequence_level`: low, medium, high, critical
- `created_by`, `chair_user_id`
- `scheduled_at`, `convened_at`, `closed_at`
- `brief_version`, `brief_digest`
- `created_at`, `updated_at`

### Cabinet participant
- `id`, `meeting_id`, `role_key`, `role_version`
- `participant_type`: human or ai_capability
- `capability_alias`: nullable for human; an approved Roy AI alias for AI
- `qualification_snapshot_id`: captured from the gateway response/qualification service
- `required`, `independence_group`, `status`
- No raw provider API key, arbitrary model identifier or user-supplied endpoint is accepted.

### Evidence reference
- `id`, `meeting_id`, `source_system`, `source_ref`, `source_version`
- `retrieved_at`, `source_updated_at`, `classification`, `integrity_digest`
- `claim_ids` and `relevance`
- Evidence payload remains in its source system where feasible; only approved excerpts are copied under the applicable data policy.

### Position and challenge
- `id`, `meeting_id`, `participant_id`, `stage`, `version`
- `content_schema_version`, `content`, `evidence_refs`, `assumptions`, `uncertainties`
- `confidence_label` (qualitative unless calibrated), `created_at`, `content_digest`
- Position stages: initial, response, challenge, assurance.
- Records are append-only; revisions create new versions linked to prior records.

### Resolution
- `id`, `meeting_id`, `version`, `status`
- `recommendation`, `options`, `risk_register`, `financial_implications`, `legal_implications`
- `dissent`, `assurance_findings`, `conditions`, `proposed_work`
- `content_digest`, `submitted_at`, `decided_at`
- A resolution is a recommendation package. It is not an execution command.

### Human decision
- `id`, `resolution_id`, `decision`: approve, reject, defer
- `decided_by`, `reason`, `conditions`, `decided_at`
- `resolution_digest` and policy snapshot
- Append-only. The authenticated user must hold the explicit decision permission and satisfy approval policy.

### Execution proposal
- `id`, `resolution_id`, `work_item_ref`, `action_key`
- `payload_digest`, `scope_snapshot`, `budget_limit`, `deadline`, `acceptance_criteria`
- `status`: proposed, awaiting_approval, admitted, running, succeeded, failed, cancelled
- Must link to the existing PENTAGON approval/run control plane. No Cabinet-only executor is introduced.

## 2. API surface

All endpoints require authenticated user session, active workspace membership, RBAC permission and workspace RLS. The server derives organisation/workspace identity from verified active context.

| Method | Path | Permission | Purpose |
|---|---|---|---|
| POST | `/meetings` | `cabinet.meeting.create` | Create draft |
| GET | `/meetings` | `cabinet.meeting.read` | List workspace meetings |
| GET | `/meetings/{meeting_id}` | `cabinet.meeting.read` | Meeting detail and status |
| PATCH | `/meetings/{meeting_id}` | `cabinet.meeting.manage` | Edit draft only; version brief |
| POST | `/meetings/{meeting_id}/participants` | `cabinet.meeting.manage` | Add/remove participants before convening |
| POST | `/meetings/{meeting_id}/convene` | `cabinet.meeting.convene` | Freeze brief and participant snapshot |
| POST | `/meetings/{meeting_id}/evidence` | `cabinet.evidence.attach` | Attach authorised evidence references |
| POST | `/meetings/{meeting_id}/deliberations` | `cabinet.deliberation.request` | Request bounded independent positions |
| GET | `/meetings/{meeting_id}/positions` | `cabinet.meeting.read` | Read positions and challenge history |
| POST | `/meetings/{meeting_id}/challenges` | `cabinet.deliberation.challenge` | Submit a challenge stage |
| POST | `/meetings/{meeting_id}/assurance` | `cabinet.assurance.request` | Run independent assurance |
| POST | `/meetings/{meeting_id}/resolutions` | `cabinet.resolution.submit` | Freeze and submit resolution |
| POST | `/resolutions/{resolution_id}/decision` | `cabinet.resolution.decide` | Human approve/reject/defer |
| POST | `/resolutions/{resolution_id}/execution-proposals` | `cabinet.execution.propose` | Convert approved conditions into proposed bounded work |
| POST | `/execution-proposals/{proposal_id}/admit` | Existing policy/approval + `agent.run.request` where applicable | Link to existing execution admission |
| POST | `/meetings/{meeting_id}/cancel` | `cabinet.meeting.cancel` | Cancel and audit |
| GET | `/meetings/{meeting_id}/audit` | `audit.read` plus cabinet scope | Read authorised audit trail |

## 3. State transition rules

- Draft may be edited; convening freezes the brief and participant set.
- Scheduled may be rescheduled or cancelled by an authorised manager.
- Convened may enter briefing only after required participants and evidence policy checks pass.
- Independent positions may start only after the brief digest is frozen.
- Peer positions remain hidden from participants until all required first-pass submissions are persisted or the configured deadline is reached.
- Challenge requires at least one valid initial position and an assigned challenger.
- Synthesis requires all required stages to complete or be explicitly marked unavailable with a reason.
- Resolution submission requires assurance completion where required and a valid evidence/qualification snapshot.
- Decision is only possible against the latest submitted resolution digest.
- Approved resolution may create execution proposals; it does not dispatch them.
- Deferred resolution remains open with explicit missing information and owner; rejected resolution cannot generate execution proposals.
- Any material change creates a new version and invalidates prior decisions for that version.

Every transition is a server-side command with optimistic concurrency (expected version), idempotency key and append-only audit event. Illegal transitions return conflict; missing policy/permission returns denial.

## 4. Deliberation request envelope

The PENTAGON orchestration service sends the Roy AI Gateway:
- PENTAGON application identity (server-side credential only);
- approved capability alias;
- task family, purpose, data classification and consequence;
- role-scoped messages and approved evidence references/excerpts;
- strict output schema/version;
- correlation ID, idempotency key, deadline and token budget;
- mode limited to the capability contract.

The browser cannot set model/provider IDs, capability qualification, data class, tool grants, provider endpoint or system policy. The Gateway returns request ID, selected approved capability metadata, result, schema version, usage/latency, qualification snapshot, limitations, uncertainty and escalation state. PENTAGON persists only required metadata and approved output.

## 5. Output validation

All model output is untrusted input. Validate:
- schema and version;
- maximum payload size and nesting depth;
- references only to evidence IDs attached to this meeting;
- no arbitrary URLs, commands, credentials or tool invocations;
- claim status: supported, contested, assumption, inference or unknown;
- numeric claims include units, assumptions and reproducible calculation references where relevant;
- role mandate and allowed output type;
- no instruction to change policy, permissions or approval requirements.

Invalid output is rejected and recorded; it is not silently repaired into a valid-looking decision.

## 6. Idempotency, concurrency and audit

- Unique idempotency key per workspace and command type.
- Meeting and resolution writes use version checks.
- Duplicate deliberation requests return the original job/result; changed payload under same key returns conflict.
- Every command writes an audit event with actor, workspace, action, resource, correlation ID, request digest, result and policy version.
- Raw prompts, restricted source payloads, credentials and model secrets are excluded from audit metadata.
- Position, challenge, assurance, resolution and decision records are append-only.

## 7. Error semantics

- `403`: permission or policy denied.
- `404`: resource absent or not visible in the active workspace.
- `409`: illegal state transition, stale version, duplicate key with changed payload, or resolution digest mismatch.
- `422`: invalid schema, role assignment, evidence reference or output.
- `503`: no eligible qualified capability or Gateway unavailable; no silent fallback.
- Partial deliberation is represented as partial, not successful completion.

## 8. Non-functional requirements

- Tenant/workspace RLS on every Cabinet-owned table.
- No cross-workspace lookups by client-supplied identifiers.
- Server-side service identity and secret references only.
- Strict request/response size limits, bounded concurrency and deadlines.
- Structured audit correlation across PENTAGON and Roy AI.
- Accessibility, responsive layout and clear distinction between AI recommendation and human decision.
- Retention and export policy aligned to workspace data classification.

## 9. Compatibility

The Cabinet must reuse existing PENTAGON identity, policy rules, approval requests/decisions, audit events, task/objective resources and runtime run admission. Do not duplicate those records or bypass existing high/critical approval thresholds.
