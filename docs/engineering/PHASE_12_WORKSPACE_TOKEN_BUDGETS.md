# Phase 12 — Workspace monthly token budgets

- Every workspace receives a configurable monthly token-unit ceiling (default 1,000,000).
- Run admission reserves an allowance for all retry attempts before creating the approval request. PostgreSQL row locks serialize reservations for the same workspace and month.
- Per-attempt allowance uses canonical input UTF-8 byte length, a fixed 2,048-unit prompt overhead and the API/worker-shared maximum output-token cap.
- Reservations remain held across retryable failures; success settles worker-reported usage plus full allowances for prior failed attempts. Terminal failure and in-run cancellation settle attempted allowances. Cancellation before the first attempt releases the reservation.
- Settlement is idempotent. Periods, budget policy and reservations have tenant RLS.
- Workspace owners may inspect and change/disable the monthly quota in Run Operations. Reducing the limit below already consumed plus reserved units is rejected.

## Configuration

- PENTAGON_DEFAULT_MONTHLY_TOKEN_BUDGET: default 1,000,000 units; allowed range 10,000–1,000,000,000.
- PENTAGON_MAX_OUTPUT_TOKENS: output cap from 128–4,096; passed consistently to the API and worker.
- Existing workspaces receive their default policy lazily at first usage/budget read or run admission.

## Accounting limits

The prompt allowance is a conservative byte-based estimate, not provider-specific tokenization. Settled actual usage is worker-reported. This is not a USD spend cap, model-price registry, invoice reconciliation, or provider failover system. Those remain separate production controls.
