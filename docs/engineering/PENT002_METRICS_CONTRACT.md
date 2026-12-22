# PENT-002 Engineering Metrics Contract

## Endpoint

`GET /api/v1/engineering/metrics?days=7|30|90`

The endpoint is a read-only workspace report. It must not provision a token budget, create a monthly period, acquire write locks, mutate ledger rows or commit a transaction. Budget provisioning and reservation remain in the existing budget lifecycle.

## Authorisation

The endpoint requires `engineering.metrics.read`. The permission is workspace-scoped and granted to workspace owners and admins only. Organisation ownership does not confer metrics access to a workspace where the principal has a member or viewer role. Platform administrators retain the existing wildcard grant. Agent execution visibility remains controlled independently by `agent.run.read`.

## Window semantics

- Runs and model-usage events are filtered by `created_at` within the selected UTC reporting window, inclusive of the current snapshot time.
- Run states are reported independently: awaiting approval, queued, claimed, running, succeeded, failed and cancelled.
- `terminal` is succeeded + failed + cancelled. `completed_runs` is succeeded + failed. Success rate is succeeded / completed_runs; cancelled runs are excluded from that denominator and are separately visible.
- Average duration is a database aggregate over runs in the selected created-at window with valid start/completion timestamps. Negative durations are excluded.
- Usage daily buckets are UTC calendar dates. Token counts are not monetary cost; monetary-cost authority remains the Roy AI Platform / General Intelligence Index.
- Provider/model groups are ordered by total tokens and capped at 50; source groups are capped at 20. Both responses include total/returned/truncated metadata.
- Agent detail rows are capped at 100, with total registered count, active count and truncation metadata. Run and usage statistics on those rows use the selected reporting window.
- Task status totals and overdue tasks are workspace-lifetime/current-snapshot figures. `completed_in_window` uses `updated_at` as its completion-window proxy because the task schema does not persist a dedicated completion timestamp; the response exposes that basis explicitly.
- The token budget is a separate current-month snapshot. It is not narrowed to the run/usage reporting window and a missing budget is represented by configured defaults without persisting them.

## Performance and tenancy

All report queries must constrain both `organisation_id` and `workspace_id`. Large collections must be aggregated in SQL and response detail lists must remain bounded. PostgreSQL row-level security remains an additional isolation boundary, not a substitute for explicit tenant predicates.

## Release acceptance

Before production approval, run the backend unit suite and the CI PostgreSQL migration/integration suite with the restricted `pentagon_app` role. Validate authentication/permission enforcement, tenant isolation, budget-ledger non-mutation, aggregate correctness, and the metrics endpoint under representative data volume. Staging smoke tests and operational readiness remain separate release gates.


## Release-candidate reconciliation

The metrics read permission is resolved within the existing organisation/workspace scope model. `engineering.metrics.read` is a workspace-scoped permission and is granted to workspace owners and admins only. Organisation ownership does not confer metrics access to a workspace where the principal has a member or viewer role. Platform administrators retain the existing explicit wildcard grant. The production overlay continues to use the release candidate's approved external TLS reverse-proxy contract; the separate Caddy overlay from the PENT-002 source branch is intentionally not imported.
