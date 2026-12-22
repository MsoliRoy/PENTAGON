# Governed Run and Worker Lifecycle Acceptance — Release Candidate

## Scope

This increment proves the current advisory-only run control plane against PostgreSQL through the real FastAPI routes. It does not grant arbitrary tools, shell access, browser actions, external side effects or autonomous execution.

## Automated journey

`test_postgres_policy_approval_worker_lease_and_token_settlement` verifies:

1. A workspace owner creates an enabled `agent.run.execute` approval policy.
2. An objective is activated, an advisory agent is registered/activated with no tool grants, and a task is assigned to that agent.
3. A workspace member requests the run; the API creates an approval request and reserves budget.
4. The requester cannot decide their own approval when requester approval is disabled.
5. A workspace owner approves the request; the run transitions from `awaiting_approval` to `queued`.
6. A scoped worker credential is issued. Invalid worker credentials are rejected.
7. The worker claims the approved run and receives a lease token.
8. A mismatched lease token is rejected; the correct worker instance can start, heartbeat and complete the run.
9. Completion records provider usage, emits run events and settles token reservations.
10. Replaying completion is rejected.
11. A second run is rejected by the approver, is cancelled before claim and releases its reservation rather than consuming tokens.
12. Revoking the worker credential immediately blocks subsequent worker requests.
13. The worker-credential listing does not expose token material.

## Financial integrity assertions

- Successful synthetic workload reports 100 prompt tokens and 50 completion tokens.
- The settled reservation records 150 consumed token units.
- Reserved units return to zero after successful completion.
- The rejected run's reservation is marked released with zero settled tokens.
- Token quotas remain token-unit controls, not provider USD cost or invoice accounting.

## Evidence boundary

The integration test runs against the migrated PostgreSQL schema. It does not prove provider invoice reconciliation, real external model-provider execution, real customer data operations, production workload isolation, or WAF/network protections.

## Release gates still open

- Real staging deployment and end-to-end UI acceptance.
- Real worker container and destination egress controls before adding side-effect tools.
- Independent security review and penetration testing.
- Backup/restore, monitoring/alerting, and incident response acceptance.
- Provider-specific pricing, invoice reconciliation and failover at the Roy AI Platform / General Intelligence Index layer.
