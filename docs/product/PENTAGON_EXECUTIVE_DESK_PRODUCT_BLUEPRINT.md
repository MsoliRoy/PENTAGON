# PENTAGON Executive Desk — Product and Interaction Blueprint

**Document status:** Approved design direction; product specification for discovery and design  
**Prepared:** 12 December 2026  
**Product:** PENTAGON  
**Related architecture:** [Roy AI Group Target Ecosystem Architecture](../architecture/ROY_AI_ECOSYSTEM_TARGET_ARCHITECTURE.md)

## 1. Product objective

Make PENTAGON feel like an executive desk for the Roy AI Group ecosystem—not an administration console that requires users to understand its internal modules.

The primary interaction is outcome-led:

> The user states what needs to be understood, decided or delivered. PENTAGON gathers authorised context, proposes a plan, explains the trade-offs, obtains the required authority, coordinates the relevant products and people, then reports verified outcomes.

PENTAGON must remain usable by an executive who does not know what an API, agent lease, policy action key, database ID or JSON payload is. Technical controls remain available to authorised operators, but they are not the default user journey.

This is a redesign of the experience and workflow model. It does not imply that cross-system connectors, memory, model capabilities or execution services are already implemented.

## 2. Target users and jobs to be done

| User | Primary job | Default experience |
|---|---|---|
| Group Principal / Executive | Understand the group, make decisions, direct priorities and intervene in exceptions | Executive Desk |
| Portfolio / Operations lead | Coordinate cross-company work, milestones, owners and dependencies | Workstreams and portfolio view |
| Product owner | Turn an outcome into a plan, monitor delivery and supply evidence | Mission workspace |
| Approver / Board delegate | Understand consequences, review evidence and make an accountable decision | Decision inbox |
| Product operator / engineer | Diagnose connections, worker health, contract failures and deployment issues | Advanced Operations |
| Security / platform administrator | Manage identities, policies, data scopes, service connections and emergency controls | Administration |

Permissions derive from verified user and workspace context. The interface may hide unavailable actions, but the server remains the authority and must reject unauthorised requests.

## 3. Experience principles

1. **Outcome before module.** Start with the user's question or intended result, not with a navigation tree.
2. **Progressive disclosure.** Show the smallest useful interface first; reveal technical detail only when needed and authorised.
3. **Evidence before confidence.** Important conclusions show sources, timestamps, uncertainty and missing inputs.
4. **Explain before approval.** Every material action is described in plain language before a user authorises it.
5. **Never imply execution.** A plan, approval, queued run or AI response is not a completed action.
6. **Context remains visible.** Personal, company and group workspace identity is always clear; cross-scope work is explicit.
7. **Graceful degradation.** A disconnected product or unavailable model must be visible and must not be represented as current.
8. **One coherent experience, not one monolithic database.** Users see the connected ecosystem while each product remains authoritative for its own records.

## 4. Primary information architecture

The default navigation should be small and task-oriented:

| Primary area | User-facing purpose | Internal capabilities surfaced |
|---|---|---|
| **My Desk** | What needs my attention today? | Executive overview, briefings, system pulse, key exceptions |
| **Missions** | What outcomes are we pursuing and what is happening? | Objectives, tasks, plans, dependencies, workstream status |
| **Intelligence** | What does the group need to know? | Search, research, knowledge, source evidence, specialist analysis |
| **Decisions** | What requires my authority? | Approval queue, decision records, delegated approval |
| **Systems** | Which connected products and services are working? | OXCART, EVA, ORBIT, Roy AI, GitHub and future connectors |

Advanced Operations and Administration are shown only to users with relevant privileges. They contain agent configuration, technical integration details, identity, policies, worker credentials, quotas, audit diagnostics and service health.

The existing backend resources can remain useful. The redesign changes their presentation and how users reach them; it does not require replacing the entire domain model with new tables merely to rename a menu.

## 5. My Desk — executive home

The landing screen should answer four questions immediately:

### 5.1 What needs attention?

A prioritised exception list:
- Decisions awaiting the user's authority.
- Blocked or overdue strategic outcomes.
- Material product/system incidents.
- New validated intelligence events.
- Dependencies that threaten a committed result.

Every item identifies its source system and last verification time. The list should not manufacture urgency from model sentiment or incomplete telemetry.

### 5.2 What is progressing?

A concise workstream view across authorised products:
- OXCART delivery and engineering milestones.
- EVA workflow summaries when explicitly authorised.
- ORBIT intelligence workflow states when validated and approved for sharing.
- Other product milestones only after their integration is verified.

### 5.3 What changed?

A cross-system activity timeline with filters by product, mission, person, event type and time. Each event links to the authoritative source record. A PENTAGON orchestration event is distinguishable from a product-system event.

### 5.4 What can I ask PENTAGON?

A prominent command/ask surface is available on the landing page and through a consistent global shortcut.

Suggested starter actions:
- Prepare my executive briefing.
- Show the group's overdue priorities.
- Explain what is blocking OXCART.
- Compare current mission progress with the approved plan.
- Summarise new validated ORBIT intelligence.
- Prepare a decision brief from these sources.

Starter actions are guided prompts, not hidden permissions or pre-authorised commands.

## 6. Conversational command and mission workflow

The command interface is the main entry point, but chat alone is not the product. Each request that leads to material work becomes a structured, reviewable mission.

### Step 1 — State the outcome

The user may type or dictate a natural-language request, attach an authorised document or select a guided template.

Examples:
- "Prepare OXCART for its production release."
- "Review the group's outstanding strategic objectives."
- "Prepare an executive briefing on our current project risks."
- "Assess the property exposure evidence available for this portfolio."

Do not require users to select an agent, action key, provider or workspace ID before describing the outcome.

### Step 2 — Confirm context only when needed

PENTAGON identifies the active organisation/workspace and relevant products. It asks one focused clarification when a missing detail materially changes scope, authority or data access.

It must never silently broaden access from Personal Executive to Group Headquarters or to a restricted product.

### Step 3 — Retrieve authorised evidence

The system displays the sources it intends to use and retrieves only data the user and PENTAGON service identity are authorised to access.

For each source, show:
- Product and record/document reference.
- Last updated or retrieved timestamp.
- Data classification where relevant.
- Whether the source is live, cached, stale or unavailable.

### Step 4 — Propose a plan

PENTAGON presents:
- Intended outcome and success criteria.
- Proposed work breakdown and dependencies.
- Suggested product/person/specialist owner.
- Estimated cost or resource implications where evidence exists.
- Risks, assumptions and missing information.
- Actions that require human authority.

The user can edit scope, remove tasks, change owners or ask PENTAGON to revise the plan. Do not create hidden background tasks merely because a user asked a question.

### Step 5 — Review and authorise

Before execution, the user sees an action preview in plain language, the affected product and records, the exact intended change, reversibility, required approvals and the evidence supporting the proposal.

The backend binds approval to the exact command payload and revalidates source permissions immediately before the command is executed.

### Step 6 — Monitor and intervene

The mission view shows a readable timeline:
- Proposed.
- Awaiting decision.
- Approved.
- Queued.
- In progress.
- Blocked / needs input.
- Completed and verified.
- Failed / cancelled.

The user can inspect evidence, ask why a step is blocked, pause eligible work or cancel where the source system supports cancellation. Status is refreshed from source systems, not inferred from an agent's narrative.

### Step 7 — Verify and close

A mission is complete only when each required deliverable has source-system evidence or a human acceptance record. The final report summarises:
- What changed.
- Which product performed the action.
- Source record links and evidence.
- What remains outstanding.
- Actual usage/cost where reliably measured.
- Who approved and who/what executed.

A model response or HTTP acknowledgement alone cannot close a mission.

## 7. Mission workspace

The mission workspace replaces the need to navigate manually between several technical modules to understand one outcome.

Recommended layout:

- **Summary:** goal, owner, priority, deadline, status and health.
- **Plan:** task graph, dependencies, owners, specialist recommendations and acceptance criteria.
- **Evidence:** source documents, product records, events and model analysis with provenance.
- **Decisions:** approvals, rationale, approver quorum and expiry.
- **Activity:** cross-system timeline with correlation IDs available in expanded detail.
- **Results:** verified deliverables, exceptions and completion report.

A task can be owned by a person, a product team or an approved specialist workflow. The interface must not imply that an agent is working merely because an agent record exists.

## 8. Specialist interaction

Users should choose specialists by purpose, not configure AI internals.

A specialist profile should explain:
- Mandate and supported tasks.
- Products and knowledge sources it may access.
- Capability qualification and status.
- Data classes it may process.
- Actions it may propose versus perform.
- Human approval requirements.
- Known limitations and quality evaluation date.

A user can select a specialist or ask PENTAGON to recommend one. Recommendations explain why that specialist fits the task. The specialist's permissions are fixed by server-side grants and policy, not by the user prompt or model output.

The same interface should display a clear state:
- Registered only.
- Available for advisory analysis.
- Awaiting capability qualification.
- Requires an approved worker.
- Paused / disabled.
- Available for a specific authorised action.

Do not present every registered agent as an active employee or autonomous worker.

## 9. Decisions inbox

Replace technical approval payload forms with a consistent decision card.

Every decision card must show:
1. **Requested decision:** approve, reject or request changes.
2. **Purpose:** why the action is proposed.
3. **Product and target:** where the action takes place and what record is affected.
4. **Change preview:** before/after or precise proposed effect.
5. **Evidence:** source links, data freshness and material assumptions.
6. **Risk:** impact, reversibility and failure/rollback path.
7. **Authority:** required roles, number of distinct approvers and expiry.
8. **Audit:** requester, approvers, timestamps and final disposition.

Critical actions require the defined multiple-approver policy. Routine pre-authorised actions may later execute under narrow, reversible and monitored rules, but only after a separate risk and authority review.

## 10. Systems directory and connection status

The Systems area displays OXCART, Roy AI, EVA, ORBIT and other approved products.

Use honest connection states:
- **Planned:** no connection configured.
- **Configured:** settings exist but no verified contract/health test.
- **Connected — read-only:** query contract and service identity verified.
- **Approval required:** write contract exists but every command requires authorisation.
- **Write enabled:** only the named, scoped actions are authorised.
- **Degraded:** service is reachable but failing a defined health/contract check.
- **Unavailable:** last checks failed or the source is unreachable.
- **Suspended:** manually disabled or revoked.

A system card includes purpose, owner, permitted data, available functions, last successful check, current environment and recent errors. Technical endpoint, schema and request IDs are expandable for operators.

Never use a generic green "Connected" badge to imply all product functions are enabled.

## 11. Progressive disclosure and learning curve

Provide two experience levels, with a clear transition and no loss of capability.

### Executive mode — default

- Natural-language command entry.
- Guided mission templates.
- Plain-language recommendations.
- Visual task plans and status.
- Simple decision cards.
- Source evidence and clear limitations.
- Contextual explanations such as "Why am I seeing this?" and "What happens next?"

### Advanced Operations — role-gated

- Agent registry and capability settings.
- Integration scopes and schema versions.
- Policy rule administration.
- Worker credentials and runtime events.
- Model/provider routing and quotas.
- Audit diagnostics, request IDs and correlation traces.
- Identity, service accounts and security configuration.

Do not expose UUIDs, JSON editors, action keys, lease tokens, database connection strings or raw provider configuration to ordinary executive users. These remain operator-only diagnostics.

## 12. Onboarding and first-run experience

On first login:
1. Explain the difference between Personal Executive and Group Headquarters.
2. Require the user to choose the correct initial context; do not silently select the first workspace.
3. Show which products are connected, read-only or not yet available.
4. Offer a synthetic sample mission that demonstrates plan → review → approval → result.
5. Explain that AI analysis may be incomplete and show how sources are displayed.
6. Introduce relevant actions based on the user's permissions.

The sample mission must use synthetic content and must not contact live product systems or create real external side effects.

## 13. Interaction, accessibility and feedback requirements

- Responsive desktop and mobile layouts.
- Keyboard-first navigation and visible focus indicators.
- Semantic controls and accessible labels.
- High contrast, readable typography and consistent status vocabulary.
- Clear loading, empty, stale, disconnected, permission-denied and failure states.
- Optimistic UI only for reversible local presentation; authoritative state updates wait for server confirmation.
- No hidden destructive actions or ambiguous icon-only controls.
- Confirmation for irreversible or high-impact actions.
- Copyable support/correlation reference for failures.
- Localised date/time presentation with UTC preserved in audit records.
- Reduced-motion support and no status communicated by colour alone.

## 14. Suggested implementation sequence

### UX foundation
- Rework navigation around My Desk, Missions, Intelligence, Decisions and Systems.
- Make active context explicit and remove silent initial workspace selection.
- Provide role-aware empty, error, stale and disconnected states.
- Keep the current domain modules available behind the new experience.

### Mission-led interaction
- Add natural-language mission intake and guided templates.
- Present a plan preview using current objective/task resources initially.
- Provide a mission view aggregating tasks, evidence, decisions and activity.
- Replace raw approval JSON forms with decision cards.

### Cross-system experience
- Add the connection directory and honest integration-state labels.
- Surface OXCART/GitHub read-only evidence first.
- Add source provenance and freshness to every cross-system summary.
- Add EVA and ORBIT only after their service contracts and data controls are accepted.

### Specialist and intelligence experience
- Add capability qualification visibility from Roy AI.
- Add a guided specialist catalogue with permissions and limitations.
- Route approved inference through Roy AI, not directly to provider endpoints.
- Add quality feedback and evaluation evidence.

### Advanced operations
- Move technical policy, credentials, worker and provider controls into role-gated administration.
- Keep a clear separation between platform health, mission status and agent status.

## 15. Acceptance criteria

The redesign is accepted when:

1. A first-time executive can identify the active organisation/workspace and understand the My Desk screen without reading engineering documentation.
2. A user can describe an outcome in ordinary language and receive a reviewable proposed plan.
3. The plan displays source evidence, missing information, ownership, dependencies and required authority.
4. No source-system write occurs before the required approval and source-side policy checks.
5. Every cross-system result links to the authoritative product record and displays its freshness.
6. Disconnected or unverified integrations are clearly marked and never represented as live data.
7. The user can monitor one mission without manually navigating to every product module.
8. Ordinary users never need to compose JSON, know UUIDs, choose an LLM provider or manage worker credentials.
9. Advanced users can still reach the full operational controls without weakening server-side authorisation.
10. AI output is clearly distinguished from verified source facts and completed actions.

## 16. Product success measures

- Time to first useful executive result.
- Percentage of users completing a first mission without assistance.
- Mission plan acceptance and plan-edit rate.
- Approval completion time by risk class.
- Percentage of important answers with clickable provenance.
- Time to identify a blocked cross-system dependency.
- User-reported clarity of decisions and next steps.
- Verified outcome completion rate.
- Error/recovery rate for mission workflows.
- Number of unauthorised or ambiguous cross-workspace actions (target: zero).

---

**Design rule:** PENTAGON should feel simple at the surface and rigorous underneath. Complexity belongs in the architecture, permissions and orchestration engine—not in the executive's daily workflow.
