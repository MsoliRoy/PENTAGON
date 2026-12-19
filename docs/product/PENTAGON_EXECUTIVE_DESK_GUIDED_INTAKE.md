# PENTAGON Executive Desk — guided entry flow

## Objective

Make PENTAGON immediately usable by an executive or workspace member without requiring them to learn the full navigation model first.

The first screen is called **My Desk**. It is the executive entry point, not a separate system of record. It summarises workspace state and gives the user one obvious next action: capture an outcome.

## First interaction

The guided intake asks for two items:

1. **Outcome title** — the objective to be achieved.
2. **Success context** — optional description of the result, constraints or context.

Submission creates a normal workspace Objective through the existing objective API and the user's existing `objective.create` permission. It does not create an agent run, approve a consequential action, dispatch a task or bypass workspace policy.

After creation, the user sees a confirmation and can continue into Objectives to break the result into tasks, assign responsibility and monitor progress.

## Access and governance

- The UI obtains active workspace permissions from the PENTAGON context endpoint.
- The API remains the authoritative permission boundary; hiding the form is not an authorisation control.
- Users with `objective.create` receive the intake form.
- Read-only users see a route to the Objectives workspace but cannot submit.
- The server retains the existing tenant, workspace and audit enforcement on objective creation.
- Default priority remains `normal`; this first flow does not infer urgency or risk from free text.

## Deliberate limitations

This is a guided objective-intake flow, not natural-language mission planning. It does not yet use an LLM to interpret intent, decompose objectives, retrieve evidence, construct a task graph or recommend agents. Such behaviour must be added as a separate governed planning step with source provenance, explicit plan preview, policy checks and human approval before any external effect.

## Next UX increments

- Context-aware next action cards for pending approvals, unowned objectives and failed runs.
- A plain-language mission planner that returns a draft plan and evidence references without executing it.
- A persistent activity timeline linking objective, task, agent run, approval and verified outcome.
- Progressive disclosure: Executive Mode first, Advanced Operations available only to authorised roles.
