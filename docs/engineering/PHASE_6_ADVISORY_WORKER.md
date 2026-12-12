# Phase 6 — Restricted Advisory Worker

## Purpose

Phase 6 connects the approved run/lease control plane to a local Ollama model for structured advisory work. It is the first worker process, not an unrestricted autonomous agent runtime.

## Deployment boundary

- The service starts only when the Docker Compose worker profile is explicitly enabled.
- The worker uses a workspace-scoped, owner-created worker credential. The token is supplied through the deployment environment and is never committed to source control.
- The worker is attached only to the dedicated internal worker network shared with the API. It is not attached to the PostgreSQL network, has no published port, and receives no Docker socket.
- The container runs as the non-root API image user with a read-only root filesystem, a no-exec temporary filesystem, all Linux capabilities dropped, no-new-privileges, and bounded CPU, memory and process count.
- The service is long-lived and requests one run at a time. It is not yet an ephemeral container per run.
- The configured Ollama endpoint is reachable through the Docker host gateway by default. Keep the Ollama listener private to the host or explicitly firewall it; do not publish it to the public internet.

## Execution contract

1. The worker claims only a queued run through the tenant-scoped worker credential.
2. It starts the run using the returned lease token and worker instance identifier.
3. It sends the run input to Ollama's /api/chat endpoint in JSON response mode. No tool definitions are sent.
4. The prompt explicitly treats task input as untrusted data and disallows claims of tool, shell, network or external action use.
5. The response must validate against a strict schema: summary, findings, recommendations and limitations.
6. The worker heartbeats its lease while inference runs. Cancellation, loss of lease or deadline stops the model task.
7. It reports a structured advisory result or a bounded, sanitised failure to the control plane.

## Non-capabilities

This worker has no shell, code execution, browser, email, GitHub, EVA, OXCART or arbitrary integration capability. It cannot grant tools or approve its own actions. It does not perform external side effects. A successful run means that the advisory result was generated and stored; it does not mean that a recommendation was implemented.

## Configuration

Set the following values in the private .env file, after creating a workspace-scoped worker token in the Agent Workforce UI:

- PENTAGON_WORKER_TOKEN
- PENTAGON_MODEL_BASE_URL (default http://host.docker.internal:11434)
- PENTAGON_MODEL_NAME (default qwen2.5:0.5b)
- PENTAGON_WORKER_INSTANCE_ID

Start it explicitly:

~~~bash
docker compose --profile worker up --build -d worker
docker compose logs -f worker
~~~

Stop it with:

~~~bash
docker compose --profile worker stop worker
~~~

The token is returned once by the UI; losing it requires revocation and replacement. Do not paste it into prompts, task descriptions, logs, GitHub issues or source control.

## Acceptance tests

CI tests the Ollama adapter using a mock HTTP transport. It verifies JSON-mode requests, absence of tool definitions, strict output validation, retry classification and credential redaction. The PostgreSQL integration tests validate the worker token, approval, lease, heartbeat, cancellation and completion boundaries independently of model inference.

## Remaining release gates

Per-run disposable sandboxes, model routing and fallback, token/cost quotas, provider latency accounting, durable queue operations, output evaluation, stronger egress allowlisting, secrets manager integration, monitoring, disaster recovery and independent penetration testing are still required before production.
