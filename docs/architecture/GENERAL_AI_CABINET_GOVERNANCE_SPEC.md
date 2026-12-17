# General AI Cabinet — Governance Specification

**Status:** Approved target architecture; implementation tranche 1  
**Product:** PENTAGON / General  
**Owner:** PENTAGON governance control plane  
**Model qualification authority:** Roy AI Platform / General Intelligence Index (GII)  
**Inference boundary:** Roy AI Gateway

## 1. Mandate

The General AI Cabinet is PENTAGON's structured executive deliberation capability. It convenes specialist AI roles around a defined decision or mission, obtains independent positions, subjects them to challenge, produces a traceable resolution package and—only after the authorised human decision—creates separately governed work.

It is not a free-form group chat, a model popularity contest, a voting system, or an autonomous board with delegated corporate authority.

The human executive remains the decision-maker. General acts as Chief of Staff and process orchestrator. Specialist roles contribute bounded analysis. The independent Assurance role tests evidence and process integrity.

## 2. System ownership

| Concern | Authoritative owner |
|---|---|
| Cabinet meetings, membership, role mandates, deliberation, resolutions, approvals and execution authorisations | PENTAGON |
| Model/provider registry, capability definitions, GII evaluation evidence, qualification, routing, egress policy and inference telemetry | Roy AI Platform |
| Model inference transport | Roy AI Gateway |
| Source facts and business actions | Respective product systems (OXCART, EVA, ORBIT and others) |
| Human authority and final decisions | Authorised human decision-maker under PENTAGON workspace policy |

PENTAGON must not create a parallel model registry or call model providers directly. Cabinet role membership references a qualified capability alias and policy profile, not a hard-coded model vendor. GII qualification does not grant permissions or execution authority.

## 3. Cabinet roles

Initial role catalogue (configurable by workspace governance):

| Role | Mandate | Required challenge |
|---|---|---|
| General — Chief of Staff | Frame the question, orchestrate process, reconcile positions and prepare the decision memorandum | Must disclose synthesis limits and cannot suppress dissent |
| Strategy | Strategic fit, options, sequencing, second-order effects | Challenge assumptions and strategic opportunity cost |
| Finance | Capital allocation, liquidity, unit economics, FX and downside scenarios | Reconcile quantitative claims to evidence and assumptions |
| Risk & Security | Operational, cyber, model, concentration and execution risk | Identify control failures, threat paths and residual risk |
| Legal & Governance | Authority, enforceability, regulatory and governance constraints | Distinguish legal evidence from model inference; escalate jurisdictional uncertainty |
| Technology & Operations | Architecture, delivery feasibility, dependencies and operational resilience | Validate claims against system evidence and acceptance criteria |
| Research & Intelligence | External evidence, source quality, competing explanations and uncertainty | Trace material claims to sources and identify stale/weak evidence |
| Independent Assurance | Evidence integrity, process compliance, bias, omissions and dissent | Cannot be the same logical participant as the primary analyst for the same assertion |

Roles are functional mandates, not promises that a particular model or model count will be used. Roy AI may route a role to a qualified capability. If no qualified capability is enabled for the task's data class and consequence level, the role is marked unavailable; the system must not silently substitute an unqualified model.

## 4. Meeting lifecycle

`draft → scheduled → convened → briefing → independent_positions → challenge → synthesis → resolution_pending → approved | rejected | deferred → closed`

Any non-terminal meeting may be cancelled by an authorised user. Expiry and failed qualification are explicit terminal or paused states; they must never be represented as successful deliberation.

- **Draft:** topic, objective, scope, participants, data classification, consequence and expected output are defined.
- **Scheduled:** meeting time and invited human participants are recorded.
- **Convened:** the system freezes the meeting brief version and participant/capability snapshot.
- **Briefing:** authorised evidence is assembled with source, timestamp, owner and classification.
- **Independent positions:** each specialist produces an initial position without seeing other specialists' responses.
- **Challenge:** designated critics question evidence, assumptions, uncertainty and feasibility. The original analyst can respond; original content is not overwritten.
- **Synthesis:** General prepares a structured decision memorandum. Dissent and unresolved questions remain visible.
- **Resolution pending:** a resolution package is frozen and submitted for human decision.
- **Approved/rejected/deferred:** the human decision and any conditions are recorded. Deferral requires a reason or an explicitly assigned information gap.
- **Closed:** meeting is closed after decision and, where applicable, authorised work is separately admitted.

A meeting cannot move to resolution if required roles failed, source evidence is materially incomplete, a hard policy gate failed, or the assurance stage is absent where required.

## 5. Independent deliberation protocol

1. Freeze a versioned brief and the authorised evidence bundle.
2. Dispatch identical, role-scoped evidence to independent first-pass participants.
3. Persist each initial position before exposing any peer position.
4. Run structured cross-examination: evidence, assumptions, counterfactuals, downside, dependencies and falsification conditions.
5. Preserve every material challenge and response as a separate record.
6. Ask Assurance to inspect provenance, arithmetic, policy compliance, unsupported assertions and omitted dissent.
7. General synthesises positions without averaging away material disagreement.

No majority vote is used as a substitute for evidence. A consensus label is descriptive only. The resolution must state which claims are supported, contested, assumed or unknown.

## 6. Decision memorandum and resolution package

Every resolution package contains:

- decision question and requested authority;
- concise executive recommendation and confidence/uncertainty statement;
- options considered, including the status quo;
- material evidence with provenance and retrieval timestamps;
- assumptions, sensitivities and scenario boundaries;
- financial, legal, operational, security and reputational implications as relevant;
- principal risks, controls, owners and residual risk;
- specialist positions and material dissent;
- Assurance findings and unresolved exceptions;
- implementation work proposed, dependencies, budget envelope and acceptance criteria;
- expiry/review trigger and rollback/stop conditions.

The resolution package is versioned and content-hashed. Changes after submission create a new version and invalidate any approval bound to the prior hash.

## 7. Authority and autonomy

Autonomy is scoped per task and policy, not inferred from role seniority or model score.

| Level | Permission | Cabinet boundary |
|---|---|---|
| L0 Observe | Read authorised evidence, monitor and analyse | Permitted when source permissions allow |
| L1 Recommend | Produce options and recommendations | Default Cabinet mode |
| L2 Bounded internal execution | Execute an exact, approved internal task under existing worker controls | Separate execution admission, payload hash, tool scope, budget, deadline and acceptance criteria required |
| L3 Consequential action | Payments, contracts, external commitments, production changes, sensitive-data mutation | Explicit human authorisation and source-system approval required; never delegated by Cabinet resolution alone |

A Cabinet recommendation is not an execution grant. A meeting approval is not a worker credential. Existing PENTAGON policy, approval and run-control mechanisms remain authoritative and must be revalidated at execution time. Models cannot self-approve, approve one another's permissions, elevate their own autonomy, or alter approval thresholds.

## 8. Trust and assurance controls

Trust is conditional, capability-specific and revocable.

### Qualification
- Use only GII-qualified and PENTAGON-allowlisted capability aliases.
- Qualification must be valid for the task family, data class, consequence and requested mode.
- Record the qualification snapshot/version used for each inference.
- Hard gates override aggregate scores. An overall score cannot compensate for a failed security, reliability or policy gate.

### Independence
- Initial opinions are generated independently before peer disclosure.
- Primary analysis and independent assurance are separate logical participants.
- Where practical, use different qualified model profiles or independent evidence mechanisms for critical claims.
- Model diversity alone is not proof of independence; shared provider, training, retrieval or prompt dependencies must be disclosed when known.

### Evidence
- Material factual claims require source references or explicit classification as assumption/inference.
- Numeric outputs require reproducible calculations or source-backed inputs.
- External claims require source date and freshness assessment.
- The verifier must use deterministic checks, source-system reads or independently retrieved evidence where possible; another LLM's agreement is not verification.

### Sycophancy and calibration
- Evaluate whether participants challenge false premises, state uncertainty, abstain and preserve minority evidence.
- Record confidence with calibration evidence where available; do not present subjective confidence as a probability.
- Monitor unsupported-claim rate, correction rate, abstention quality, policy violations, drift and adversarial robustness.

### Revocation and emergency controls
- Suspend a capability alias, model profile, provider route, participant role or the entire Cabinet.
- Revoke credentials and prevent new dispatches; stop queued work where supported.
- Preserve audit evidence and existing decision records.
- Requalification is required before reactivation.

## 9. Immutable records and privacy

Record meeting identity, workspace, participants, role/capability snapshot, model and qualification metadata exposed by Roy AI, prompt/brief version hashes, evidence references, initial positions, challenges, assurance findings, resolution versions, human decisions, approvals, execution references and outcomes.

Audit events and human decisions are append-only. Corrections are compensating records; historical entries are not edited in place.

Do not duplicate sensitive source payloads into audit metadata. Apply workspace RLS, least-privilege access, data classification, retention policy and deletion obligations to meeting content. Logs must not contain credentials, raw secrets or unnecessary restricted prompts.

## 10. Failure behaviour

- Missing capability qualification: fail closed; mark role unavailable.
- Gateway timeout or provider outage: explicit partial meeting state; no silent provider substitution.
- Invalid structured output: reject, record validation failure and retry only within bounded policy.
- Evidence source unavailable: label evidence gap; do not fabricate.
- Assurance conflict: block resolution or require an explicit human exception under policy.
- Revoked membership or policy: stop access and invalidate pending dispatches/approvals as required.
- Changed brief or resolution hash: require a new approval.
- Any model-generated instruction to bypass controls is treated as untrusted content.

## 11. Release boundary

This specification authorises design and implementation of the Cabinet control plane. It does not activate a live inference route, grant new tools, create provider credentials, enable autonomous external actions or declare the platform production-ready. Runtime activation requires GII qualification, application allowlisting, tests, staging acceptance and explicit operator enablement.
