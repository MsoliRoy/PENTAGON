# PENTAGON / General — GII Integration Plan

## Objective

Integrate General with the authoritative General Intelligence Index in Roy AI Platform without creating a second model registry, provider adapter layer or inference route in PENTAGON.

## Work packages

| ID | Work | Dependency | Acceptance |
|---|---|---|---|
| GEN-GII-01 | Reconcile PENTAGON's current direct Ollama advisory worker path | Roy AI Gateway contract | Direct provider call identified and migration boundary agreed |
| GEN-GII-02 | Add server-side Roy AI client adapter | GEN-GII-01, Roy AI endpoint/credential readiness | PENTAGON application identity only; secrets never reach browser or model prompt |
| GEN-GII-03 | Add capability request/response contracts | Roy AI capability API and schema | Typed validation; unknown capability and unsupported modes fail closed |
| GEN-GII-04 | Add task-family and data-class mapping | PENTAGON task taxonomy and data governance | Trusted server-side classification; caller cannot elevate class |
| GEN-GII-05 | Integrate hybrid response envelope | Roy AI ensemble/assessment response contract | Correlation, usage, qualification metadata, uncertainty and dissent preserved |
| GEN-GII-06 | Add PENTAGON observability and audit correlation | GEN-GII-02–05 | Cross-system IDs and minimal audit metadata; no sensitive prompt logging |
| GEN-GII-07 | Add operator-visible capability status | Roy AI read-only capability endpoint | Shows enabled/disabled/qualification state without exposing provider internals |
| GEN-GII-08 | Synthetic integration pilot | All above | Contract, security, quota, timeout and rollback tests pass |

## Non-goals

This integration does not:
- implement model scoring or qualification inside PENTAGON;
- store provider API keys in PENTAGON's business database;
- bypass Roy AI policy with direct provider calls;
- enable confidential/restricted external inference;
- grant models tools or autonomous execution;
- authorise cross-product actions.

## First implementation gate

Do not replace the current direct Ollama URL with the Gateway URL alone. The Gateway's PENTAGON capability allowlist is currently empty and the legacy Qwen model is not strictly qualified. First complete Roy AI GII qualification and PENTAGON application enablement. Until then, retain synthetic/local-only testing.
