# Phase 4 — Policy and Approval Governance

## Scope

Phase 4 adds explicit workspace policy rules and a human approval workflow. Policy evaluation is fail-closed: an action without an enabled rule is denied. A rule can explicitly deny an action or require approval at a declared risk level.

## Policy controls

- Rules are unique by organisation, workspace and action key.
- Only owners with `policy.manage` can inspect or change rules.
- Supported effects: `require_approval` and `deny`.
- Supported risk levels: low, medium, high and critical.
- High and critical actions require at least two approvals; one to three distinct approvers are supported.
- Approver roles are explicit per rule and limited to owner/admin roles in this release.
- Approval windows are bounded from five minutes to seven days.
- Missing or disabled rules do not authorise an action.

## Approval lifecycle

`pending → approved | rejected | expired | cancelled`

A request records the action key, resource reference, reason, JSON payload, SHA-256 digest of canonical JSON, and a snapshot of required approver roles and requester self-approval policy. Decisions are append-only and unique per approver, and are written to the audit stream. Approver eligibility and requester self-approval are snapshotted when the request is created, so subsequent rule edits cannot silently change an in-flight request. A requester cannot approve their own request unless the owner-managed policy explicitly enables it. Rejection or requester/owner cancellation resolves the request immediately; approval resolves only after the configured number of distinct approvers has approved. A request is cancelled and audited when its governing policy is disabled, changed to deny, or its payload digest fails integrity verification.

The database applies workspace RLS to policy rules, requests and decisions. Runtime database privileges permit policy/request updates for lifecycle transitions, while decisions are insert-only. Audit events remain insert-only for the application role.

## Execution boundary

An approval is a governance record, not an execution command. This phase does not start workers, invoke integrations or perform external side effects. The eventual execution service must re-evaluate active policy, verify approval status and expiry, bind the exact action payload to its stored digest, and re-check service identity and granted tool scope immediately before execution. A changed payload requires a new request and approval.

## Validation

PostgreSQL integration coverage verifies fail-closed policy evaluation, workspace-scoped rule creation, payload digest persistence, requester self-approval denial, role-authorised approval and audit events. Worker isolation, policy simulation, multi-party escalation UX, deployment hardening, monitoring and security review remain outstanding.
