# Phase 6 — Restricted Advisory Worker

## Delivery

Phase 6 adds an opt-in Python worker that turns an approved control-plane run into a bounded, text-only advisory result. The worker is separate from the API and web services and does not start under the default Compose profile.

The worker authenticates with a workspace-scoped credential, claims only API-authorised runs, maintains the database lease with heartbeats, stops on cancellation or lease loss, and submits a structured result with provider/model identifiers, token counts and latency. The API revalidates authority at claim, start, heartbeat and completion.

## Supported model provider

The current implementation supports local Ollama through its /api/chat endpoint.

Configuration is read from the worker environment:

- PENTAGON_WORKER_TOKEN: one-time workspace credential created from Agent Workforce.
- PENTAGON_API_BASE_URL: API base URL; defaults to http://api:8000/api/v1.
- PENTAGON_MODEL_BASE_URL: Ollama base URL; defaults to http://host.docker.internal:11434.
- PENTAGON_MODEL_NAME: model name; defaults to qwen2.5:0.5b.
- PENTAGON_WORKER_INSTANCE_ID: stable worker instance identifier.

The provider sends JSON-mode chat requests without a tools definition. It validates the model response against a strict output schema, redacts credential-shaped text, and caps the stored result below the API 32 KiB output limit. Ollama reported prompt and completion token counts and inference duration are attached to the completed run.

## Bounded operation

- Provider timeout is configurable from 10 to 600 seconds; default 120 seconds.
- Ollama generation is capped by num_predict; configurable from 128 to 4096 tokens, default 1024.
- Heartbeats are limited to 5–30 seconds against the fixed 60-second worker lease.
- Worker polling is configurable from 1 to 60 seconds; default 3 seconds.
- Worker heartbeats default to every 20 seconds against a 60-second lease.
- Runs retain the control-plane attempt limit and hard deadline.
- A completed run writes one workspace-scoped usage event containing provider, model, prompt/completion token counts and latency.
- Usage events are worker-reported telemetry, not a provider invoice, cost ledger or budget enforcement system.
- Invalid model output, provider errors and oversized results fail through bounded error codes; transient failures may use the run retry policy.

## Hardened Compose profile

The worker is defined in the repository root compose.yaml under the worker profile. The default API/web deployment does not start it.

The worker runs as the non-root API image user with a read-only root filesystem, a small no-exec temporary filesystem, all Linux capabilities dropped, no-new-privileges, and bounded memory, CPU and process count. It has no published port, Docker socket, or database network attachment. It uses a dedicated internal worker network shared with the API; this limits its direct network reachability to the API service.

After creating a workspace-scoped worker credential and configuring a protected environment file, start it from the repository root:

~~~bash
docker compose --profile worker up --build -d worker
docker compose logs -f worker
~~~

Stop it with:

~~~bash
docker compose --profile worker stop worker
~~~

The worker token is displayed only once. Store it in a protected environment/secret store, never in source control, task instructions, approval payloads or prompts. Revoke the credential in Agent Workforce to prevent further authenticated API calls.

The default Ollama address uses Docker host gateway. The Ollama service must be reachable from the worker container at the configured address; keep its listener private and do not expose an unauthenticated Ollama API to the public internet.

## Validation

Mock-transport tests validate JSON-only Ollama requests, absence of tool definitions, strict output parsing, credential redaction, UTF-8/JSON output size bounds, provider-reported usage extraction, and rate-limit retry classification. Worker tests cover successful completion with required telemetry and cancellation on heartbeat signal. PostgreSQL integration tests cover approval-gated admission, lease ownership, event history, completion, worker credential revocation, and usage-event persistence.

## Explicit limitations

This is a restricted text-only advisory worker, not a general-purpose autonomous agent. It has no shell, browser, filesystem tools, integration adapters, arbitrary tool execution or external side-effect capability. It does not mark the underlying task complete. It is a long-lived restricted container, not a disposable container per run and not a complete hostile-code sandbox.

Not yet delivered: per-run ephemeral isolation, network egress allowlisting, enforced token/cost budgets, provider failover, cloud-provider adapters, human review/acceptance workflow, full metrics/alerting, recovery drills and independent production security review.

The worker must remain opt-in until the deployment has a valid workspace-scoped credential and a trusted, reachable Ollama endpoint. PENTAGON remains not production-ready until the remaining isolation, observability, budget, deployment and security-review gates are closed.
