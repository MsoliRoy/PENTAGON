# Phase 6 — Advisory Worker and Model Provider Adapters

## Delivery

Phase 6 adds an opt-in worker process that turns an approved control-plane run into a bounded text-only advisory result. The process is separate from the API and web services and is not started by the default Compose profile.

The worker:
1. Authenticates to the PENTAGON API using a workspace-scoped one-time credential.
2. Claims only a run that the API has independently revalidated against approval, policy, task assignment, agent state, payload digest and hard deadline.
3. Starts the run and maintains the lease with periodic heartbeats.
4. Sends only the approved run input to one configured text-generation provider.
5. Stops generation on cancellation or lease loss.
6. Submits a bounded written result, provider/model identifiers, token usage and latency.
7. Reports retriable provider failures through the run state machine.

## Supported providers

### Local Ollama

- `PENTAGON_MODEL_PROVIDER=ollama`
- `PENTAGON_OLLAMA_BASE_URL=http://host.docker.internal:11434`
- `PENTAGON_OLLAMA_MODEL=qwen2.5:0.5b` (default)

Local HTTP is allowed only for explicitly local endpoints. Use HTTPS for remote inference endpoints.

### OpenAI-compatible

- `PENTAGON_MODEL_PROVIDER=openai_compatible`
- `PENTAGON_OPENAI_BASE_URL=https://api.openai.com/v1`
- `PENTAGON_OPENAI_MODEL`
- `PENTAGON_OPENAI_API_KEY`

The provider key exists only in the worker process environment. It is not placed in database records, approval payloads, audit metadata or prompts. Provider requests do not include a tools definition; no function/tool calling is supported.

## Bounded operation

- 128–4096 output token limit (default 1024).
- 10–600 second provider timeout (default 180 seconds).
- Run input and result limited to 32 KiB at the API boundary.
- Each completed run writes one append-only workspace-scoped usage event containing provider, model, prompt/completion token counts and latency. This is worker-reported telemetry, not a provider invoice or cost ledger.
- Worker poll interval limited to 1–60 seconds.
- A worker run is bound to a database lease, heartbeat, attempt budget and hard deadline.
- Provider errors are mapped to bounded error codes and retriable classes.
- Provider URL validation rejects embedded credentials, query strings, fragments and remote plain HTTP.
- The API redacts credential-shaped strings from stored worker failure messages.

## Hardened Compose profile

The worker is opt-in through `compose.worker.yaml`, separate from the default application startup. The service runs non-root with a read-only root filesystem, a small no-exec temporary filesystem, all Linux capabilities dropped, no-new-privileges, memory/CPU/process limits, and no Docker socket or database credentials.

Configure `PENTAGON_WORKER_TOKEN` using the one-time credential from the Agent Workforce screen, then start the profile:

~~~bash
docker compose -f compose.yaml -f compose.worker.yaml --profile worker up -d worker
~~~

Configure provider variables in a deployment secret store or a protected environment file excluded from version control. Revoke the worker credential in the Agent Workforce module to stop further authenticated API calls.

## Validation

Mock-transport tests validate Ollama and OpenAI-compatible response parsing, usage extraction, absence of tool definitions, rate-limit retry classification and provider URL restrictions. PostgreSQL integration tests cover approval-gated run admission, worker lease ownership, event history, cancellation/expiry reconciliation, completion and credential revocation.

## Explicit limitations

This is a restricted text-only worker, not a general-purpose autonomous agent. It has no shell, browser, filesystem tools, integration adapters, arbitrary tool execution or external side-effect capability. It does not mark the underlying task complete. There is not yet per-run ephemeral container isolation, network egress enforcement, a durable token/cost budget ledger, provider failover, output review workflow or independent production security approval. The Compose hardening is defence in depth and is not claimed as a complete hostile-code sandbox.

The worker must remain opt-in until deployment-specific credentials and a trusted model endpoint have been configured. Production activation requires the remaining isolation, observability, budget and security-review gates.
