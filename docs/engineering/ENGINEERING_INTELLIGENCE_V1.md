# Engineering Intelligence — PENTAGON v1

**Status:** Initial implementation tranche  
**Endpoint:** `GET /api/v1/engineering/metrics?days=7|30|90`  
**Authority:** Active PENTAGON workspace and `agent.run.read`

## Scope

This dashboard measures the PENTAGON workspace's own supervised agent runtime and work records. It reuses:
- `agent_runs` for queue, completion, failure and duration metrics;
- `model_usage_events` for worker-reported prompt/completion tokens, provider/model labels and latency;
- `tasks` and `agents` for delivery and workforce summaries;
- existing workspace token-budget period/reservation records for the monthly quota position.

All queries are scoped by the verified organisation and workspace from the authenticated request context. The endpoint is read-only apart from the existing lazy initialisation performed by the token-budget snapshot service. It adds no tables, migrations, provider clients or new permission namespace.

## Metric definitions

- Run success rate = succeeded / (succeeded + failed). Cancelled and non-terminal runs are excluded from the denominator.
- Average run duration uses runs with both start and completion timestamps in the selected window.
- Usage totals are worker-reported prompt and completion tokens. Coverage is the distinct number of succeeded runs with a recorded usage event divided by succeeded runs in the reporting window. Usage events attached to failed or cancelled runs contribute to token totals but not successful-run telemetry coverage.
- Average latency is the arithmetic mean of recorded model-usage event latency values.
- Overdue tasks are currently due before request time and not completed or cancelled.
- Completed in window uses the task's `updated_at` timestamp and current completed status; it is not a historical status-transition ledger.
- Workspace quota is a conservative token-unit control, not provider-native tokenization.

## Monetary cost and system ownership

PENTAGON does not calculate USD inference spend from token counts. It has no authoritative provider price schedule or invoice reconciliation. Provider pricing, model qualification and cross-provider inference telemetry belong to Roy AI Platform / General Intelligence Index. The UI explicitly shows monetary cost as not calculated in PENTAGON.

GitHub Actions, pull-request cycle time, release frequency and escaped-defect metrics are not claimed by this tranche. They require the governed read-only GitHub evidence integration and verified repository inventory. They remain a separate integration milestone.

## Security and limits

- Requires `agent.run.read`; existing workspace membership and RLS controls remain authoritative.
- Accepts only 7, 30 or 90-day windows.
- No prompt/output payloads, credentials, worker tokens or raw customer data are returned.
- No provider calls, model routing, worker activation or autonomous execution are introduced.
- No production deployment or production data access is authorised by this implementation.
