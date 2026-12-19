# Roy AI Gateway Integration — PENTAGON

**Status:** Gateway discovery complete; local all-Docker integration design and future distributed deployment model defined; Mac runtime implementation remains  
**Target branch:** `feat/roy-ai-gateway-integration`  
**Repositories:** `MsoliRoy/PENTAGON`, `MsoliRoy/roy-ai-platform`  
**Deployment scope:** Staging only  
**External providers:** Disabled unless separately approved

## 1. Executive finding

PENTAGON already has a provider abstraction and an isolated advisory execution path. The current provider implementation is Ollama-specific. Roy AI Gateway 0.3.0 exposes an OpenAI-compatible `POST /v1/chat/completions` interface and already has a registered `PENTAGON` application identity.

The integration is feasible without redesigning the PENTAGON run-control plane. The long-lived worker supervisor must own the dedicated gateway credential. Do not pass it to the disposable child. The existing child currently performs the Ollama HTTP request itself; therefore the gateway mode must execute its provider adapter in the supervisor process rather than simply adding a bearer key to the child's environment. The worker is already resource-limited at the container level, and remote inference can be bounded with request deadlines, response-size limits and strict schema validation.

Railway runtime discovery confirms that `ROY-AI-GATEWAY` has a live `staging` environment. The `roy-ai-gateway` service is online in `iad` with one running replica, zero recent failures, no active Railway warnings/criticals, and no pending Railway changes. Its Railway service domain is `roy-ai-gateway-staging.up.railway.app`, routing to container port `8080`. The service has a 500 MB persistent governance volume mounted at `/data`. The Railway variable-name inventory includes `PENTAGON_API_KEY`, but the connected Railway integration redacts values; key non-emptiness, validity and correspondence to the PENTAGON application policy have not been verified. PENTAGON itself runs in Docker on the user's Mac, not as a Railway service. Container health, local Compose project, worker status and outbound reachability from the Mac remain to be verified.

## 2. Repository evidence

### PENTAGON

Verified on `main`:

- `compose.yaml` defines the API, web, PostgreSQL, optional advisory worker and optional simulation worker.
- The advisory worker is opt-in under the `worker` Compose profile.
- The worker currently uses `PENTAGON_MODEL_BASE_URL` and `PENTAGON_MODEL_NAME` to configure Ollama.
- `pentagon/executor/provider.py` implements an Ollama-specific chat adapter using `/api/chat`.
- `pentagon/executor/isolation.py` launches a disposable child with a sanitized environment and bounded Linux resource limits; this is process/resource containment, not a separate network namespace.
- The child receives only model endpoint configuration and task input; it does not receive the worker token or control-plane API URL. However, it currently performs the provider HTTP call itself, so this child path must not be reused for authenticated gateway calls.
- `pentagon/executor/__main__.py` removes `PENTAGON_WORKER_TOKEN` from the supervisor environment after loading settings.
- The worker supervisor owns the workspace-scoped PENTAGON control-plane credential.
- Existing usage telemetry records provider, model, prompt/completion tokens and latency at run completion.
- Existing workspace monthly token budgets are token-unit controls, not a USD billing ledger.

Relevant files:
- `compose.yaml`
- `pentagon/executor/__main__.py`
- `pentagon/executor/settings.py`
- `pentagon/executor/worker.py`
- `pentagon/executor/provider.py`
- `pentagon/executor/isolation.py`
- `pentagon/executor/run_child.py`
- `tests/unit/test_executor_provider.py`
- `docs/engineering/PHASE_6_ADVISORY_WORKER.md`
- `docs/engineering/PHASE_7_DISPOSABLE_RUN_ISOLATION.md`

### Roy AI Gateway

Verified on `main`:

- Gateway version is `0.3.0`.
- FastAPI exposes `/v1/chat/completions` and `/v1/models`.
- App identity is selected by matching a bearer API key to configured application credentials.
- The `PENTAGON` app identity is already registered in `gateway/config/application_policies.json`.
- Current PENTAGON policy permits only `local/qwen2.5:0.5b`, with a 12,000-character prompt cap, 256-token output cap, 30 requests/hour and 150 requests/day.
- The only registry entry is the legacy local Qwen alias; it is marked connectivity-verified but not strict-quality-qualified.
- OpenAI and Anthropic adapters are implemented but disabled by default.
- External routes require explicit enablement, provider credentials, a model ID, an app allowlist and an accepted data-classification header.
- External-provider streaming is rejected; no automatic cloud fallback exists.
- Gateway audit records include app, model, status, latency and token usage where returned, but not prompt/response bodies.
- Gateway is bound to `127.0.0.1:8080` on the host.
- Gateway Compose joins `roy-ai-applications` and `roy-ai-inference-private`; Ollama is only on the private inference network.
- Gateway secrets are documented as server-local, mode `0600`, and must not enter source control.

Relevant files:
- `gateway/main.py`
- `gateway/configuration.py`
- `gateway/config/application_policies.json`
- `gateway/config/model_registry.json`
- `compose/gateway.compose.yaml`
- `docs/ARCHITECTURE.md`
- `docs/SECURITY.md`
- `docs/HYBRID_ROUTING.md`
- `manifest.yaml`

## 3. Compatibility assessment

| Area | Finding | Decision |
|---|---|---|
| API contract | Gateway accepts OpenAI Chat Completions shape; PENTAGON currently emits Ollama `/api/chat` | Add a gateway adapter with strict response normalization |
| Application identity | PENTAGON identity is registered | Reuse it; do not create a second identity |
| Credential boundary | Child currently receives model endpoint config only | Keep gateway key in supervisor; never pass it to child |
| Process isolation | Disposable child is a fixed trusted model operation, not hostile-code isolation | Preserve the existing isolation guarantees |
| Network | PENTAGON runs in Docker on macOS; gateway runs on Railway staging | PENTAGON makes outbound HTTPS requests to the Railway service domain. Railway private DNS is not available to the Mac container. |
| Model policy | PENTAGON policy allows only legacy local alias | Keep local alias as staging baseline; do not enable cloud aliases in this change |
| Output budget | Gateway current output ceiling is 256 tokens, PENTAGON worker default is 1,024 | Resolve by an explicit staging policy change only after workload/quality testing |
| Streaming | External streaming unsupported; current worker uses non-streaming output | Use non-streaming requests |
| Usage | Gateway records token usage; PENTAGON records per-run usage | Reconcile identifiers and avoid treating duplicated records as additive spend |
| Runtime | Railway gateway staging deployment verified; Mac Docker worker runtime not yet inspected | Require read-only Docker-on-Mac discovery before local worker changes |

## 4. Required target design

1. PENTAGON worker supervisor authenticates to the PENTAGON control plane exactly as it does today.
2. The supervisor owns a separate, PENTAGON-specific Roy AI Gateway credential loaded from a protected runtime secret.
3. In gateway mode, instantiate an OpenAI-compatible `GatewayProvider` in the trusted worker supervisor. Do not pass the gateway key or gateway request capability into `DisposableRunExecutor` or the child environment.
4. The supervisor validates request shape, fixed HTTPS origin/path, model alias, payload size and data-classification policy before making a request.
5. The supervisor calls `https://roy-ai-gateway-staging.up.railway.app/v1/chat/completions` with the PENTAGON application identity and bearer credential held only in supervisor memory.
6. The supervisor validates the response schema and usage metadata, then returns the normalized result through the existing `ModelProvider` contract.
7. The supervisor submits the accepted result through the existing PENTAGON control-plane client.
8. Existing approval, workspace scope, run leases, cancellation, retry, audit and token settlement remain authoritative. The Ollama/disposable-child mode remains available as an explicit reversible mode.

The gateway provider must not become a general-purpose HTTP proxy. The trusted supervisor makes only the fixed Chat Completions request to the fixed gateway origin, with bounded payload/response sizes, explicit model alias, non-streaming mode and strict timeouts. The forward-proxy sidecar provides network destination restriction only; it must not inject or hold application credentials.

## 5. Network and transport design

Two deployment modes must be supported without changing the application contract.

### Mode A — Local integrated test environment (current development target)

Run PENTAGON and Roy AI Gateway as separate Docker Compose projects/services on the Mac. For the end-to-end integration test, run a local gateway container built from `MsoliRoy/roy-ai-platform` rather than making the PENTAGON worker depend on the remote Railway gateway. Join only the PENTAGON advisory worker, PENTAGON API/control plane (where required by the current worker contract), and local gateway to a dedicated internal Docker network. Keep PostgreSQL on the database-only network. Keep the gateway's inference backend (for example, local Ollama) on a separate inference-only network shared only with the gateway and model server. Do not publish the gateway or model-server ports to the LAN; bind optional developer access to host loopback only. The worker must not receive general internet egress in this local test profile.

This gives repeatable, offline-capable integration tests on one Mac while preserving service boundaries. The gateway remains an independent service with the same OpenAI-compatible contract and application policy used in staging. Avoid copying gateway secrets into the PENTAGON repository or the child process. Use a dedicated local-only PENTAGON application key, distinct from Railway staging and production credentials.

The current PENTAGON `worker_plane` is `internal: true`, which is suitable for this local arrangement. The gateway's current Compose file attaches it to `roy-ai-applications` and `roy-ai-inference-private`; a local integration overlay must explicitly add the gateway to the dedicated PENTAGON integration network without exposing its inference network or weakening the worker network. Do not alter the existing base Compose file or the live Railway deployment as part of local discovery.

### Mode B — Remote Railway staging smoke test

The Railway gateway is already deployed at `https://roy-ai-gateway-staging.up.railway.app`. The Mac host reaches its `/health` endpoint successfully (HTTP 200). The current PENTAGON worker container is not running, so worker-container connectivity and authenticated inference remain unverified. Because PENTAGON's `worker_plane` is internal, do not open unrestricted internet egress merely to test the remote gateway. Use the local all-Docker gateway for ordinary development; run a separate, explicitly controlled remote smoke test with an approved test process/network policy when required.

### Mode C — Future distributed deployment (production target)

Treat PENTAGON API, PENTAGON worker, Roy AI Gateway, model-serving backend, and databases as independently deployable services. Do not depend on Docker bridge networks, `container_name`, `host.docker.internal`, or Compose service names across hosts. Configure explicit service base URLs through environment-specific configuration and service discovery.

Where the services share a cloud/VPC platform, use its private service networking for worker-to-control-plane and worker-to-gateway traffic. Where they run on different providers/servers, use an authenticated private overlay/VPN or tightly restricted HTTPS ingress with TLS verification, application identity, rate limits and destination allowlists. Restrict the worker service's egress to the PENTAGON control-plane API and the Roy AI Gateway only; do not give it general internet access. Keep the PENTAGON database private to the API/migration services. Keep model backends private to the gateway. No service should rely on another server's loopback address.

For stricter hostile-code isolation in a future execution mode, separate the trusted worker supervisor and disposable execution process into distinct containers or network namespaces. The current disposable child is a trusted-code process boundary with resource limits, not a hostile-code VM; it shares the worker container's network namespace.

Security controls for this public HTTPS route:

- Require TLS certificate verification; never disable HTTPS verification.
- Send the dedicated PENTAGON bearer key only from the supervisor process.
- Keep the gateway base URL fixed in trusted runtime configuration; never accept a destination URL from a task, prompt or child process.
- Do not pass bearer headers, gateway keys, provider keys or the PENTAGON control-plane credential into the disposable child.
- Apply strict connect/read timeouts, bounded request and response sizes, non-streaming mode, and a narrow model alias allowlist.
- Keep provider credentials and cloud-provider enablement inside Roy AI Gateway. Do not enable cloud providers as part of this integration.
- Keep health and model discovery endpoints free of secrets; do not print environment variable values in diagnostics.
- Treat the Railway-generated service domain as internet-reachable. Authentication is mandatory; do not describe this endpoint as private networking.

A public HTTPS route is acceptable for this controlled staging integration. A private overlay (for example, a managed VPN) can be considered later if the threat model requires network-level access restriction; it is not a prerequisite for this integration and must not be introduced as an unreviewed infrastructure dependency.

## 6. Cloud policy

Cloud providers remain disabled. This integration does not change provider enablement, model IDs, app allowlists, provider API keys or external data classes.

The current gateway classification header is caller-attested and is not content-aware DLP. Until a trusted classification control exists, external inference must remain unavailable to PENTAGON through this integration. If separately approved later, begin with public-only synthetic test content and an explicit model alias; never silently fail over from local to cloud.

## 7. Implementation work packages

### WP1 — Supervisor-native gateway provider
- Add an OpenAI-compatible `GatewayProvider` implementing the existing `ModelProvider` interface.
- Instantiate it in the trusted supervisor for gateway mode; do not route authenticated gateway requests through the disposable child.
- Keep the gateway credential exclusively in supervisor memory as a `SecretStr`/secret value and remove it from inherited process environments.
- Validate JSON shape, body size, model alias and non-streaming mode.
- Restrict destination to the fixed Railway HTTPS origin and `/v1/chat/completions` path; never accept a URL from a run payload.
- Enforce connection/read timeouts, cancellation propagation and bounded response size.
- Validate response content, token usage and strict advisory schema before settlement.
- Never log prompts, response bodies, bearer credentials or secret values.

### WP2 — Gateway provider adapter
- Implement OpenAI-compatible Chat Completions request construction.
- Preserve the existing system instruction and untrusted-payload treatment.
- Validate `choices[0].message.content` and `usage.prompt_tokens` / `usage.completion_tokens`.
- Normalize provider/model/usage/latency into the existing PENTAGON output contract.
- Fail closed on missing or malformed usage where required by settlement policy.
- No tools, streaming, provider selection from run payload, arbitrary base URLs or automatic failover.

### WP3 — Configuration and secret handling
- Add explicit gateway base URL, logical alias and secret settings.
- Keep the gateway credential in a dedicated runtime secret file/secret manager.
- Do not add credential values to `.env.example`, GitHub Actions logs, test fixtures or repository history. Inject the key only into the trusted worker supervisor container/process.
- Validate configuration at startup and fail closed when staging gateway mode is selected but required settings are absent.
- Keep the Ollama adapter as an explicit reversible mode, not an implicit fallback.

### WP4 — Restricted egress and local staging deployment
- Verify the actual Mac Compose project and running worker configuration.
- Add a forward-proxy sidecar with no host-published port and an exact allowlist for `roy-ai-gateway-staging.up.railway.app:443` only.
- Attach the sidecar to `worker_plane` and a dedicated egress network; leave the worker itself on internal `worker_plane` only.
- Confirm direct internet access from the worker remains unavailable and all proxy destinations other than the exact gateway host/port are denied.
- Confirm the gateway bearer key is used by the supervisor HTTP client only; the sidecar has no application credential.
- Keep Ollama local mode available and ensure production Compose/configuration remains unchanged.

### WP5 — Tests and acceptance
- Unit-test IPC framing, payload bounds, request allowlist, credential non-disclosure and shutdown.
- Mock-test gateway request/response, auth rejection, rate limits, timeouts, malformed JSON and missing usage.
- Test that the child environment contains no worker token, control-plane URL, gateway key, proxy credentials or provider key.
- Test local Compose service discovery and that only the intended PENTAGON services can reach the local gateway.
- Test that the local integration profile does not provide general internet egress to the PENTAGON worker.
- Test remote HTTPS mode independently with the Railway staging endpoint, without weakening the local network profile.
- Test that future distributed endpoint configuration rejects arbitrary destinations and untrusted model/provider selection.
- Test local mode regression and existing cancellation/lease behavior.
- Run all existing PENTAGON tests and CI.
- Perform staging-only end-to-end inference using synthetic, non-sensitive content.
- Reconcile gateway and PENTAGON usage records for the same test run.

## 8. Runtime discovery required before local staging validation

Railway discovery is complete for the gateway service. Before changing PENTAGON code or starting an advisory worker, collect read-only evidence from the Mac:

- PENTAGON repository working directory, current branch and commit.
- Docker Compose project and service names; image IDs, health states and restart counts.
- The actual advisory worker service/profile and whether it is running.
- Container environment variable **names only**, with secret values suppressed.
- Current PENTAGON model-provider configuration and whether Ollama is running locally.
- Whether an advisory run is active; do not disrupt in-flight runs.
- Whether the Mac host can reach `https://roy-ai-gateway-staging.up.railway.app/health`.
- Whether the worker container can reach the same HTTPS health endpoint using its normal outbound networking.
- Confirm gateway authentication with a dedicated non-production PENTAGON credential without printing the value or sending it to the child process.
- Confirm the Railway PENTAGON policy, allowed model alias and output cap are compatible with a representative synthetic test.
- Confirm no external provider route is enabled for PENTAGON.

Do not restart containers, alter Compose networking, change production configuration, rotate credentials, enable external providers or deploy any change during this discovery step. The Railway service is already deployed; the next deployment target is the local Mac PENTAGON feature branch and controlled staging test, not a Railway PENTAGON service.

## 9. Release gates

The staging integration is accepted only when:

- Gateway requests are made by the supervisor, not directly by the child.
- The child cannot read the gateway key, PENTAGON worker token or control-plane client headers.
- The gateway sees the PENTAGON application identity.
- Only the explicitly approved local model alias is available.
- No cloud provider route is enabled or exposed to PENTAGON.
- The worker reaches only the fixed Railway HTTPS origin for gateway inference; no arbitrary proxy or destination is possible.
- TLS verification is enabled and the gateway key remains supervisor-only.
- Existing workspace authorization, approval, lease, cancellation and audit behavior passes regression tests.
- Token counts reconcile between gateway audit and PENTAGON per-run usage.
- Staging smoke tests pass with synthetic data.
- Rollback to the previous Ollama worker configuration is tested.
- Production deployment and credentials remain unchanged.

## 10. Current status and next action

**Discovery status:** Repository architecture and configuration reviewed.  
**Gateway runtime status:** Railway staging service online, one replica in `iad`, zero recent failures and no pending changes.  
**Local PENTAGON runtime status:** Docker-on-Mac topology supplied by the user; container health and worker outbound path remain unverified.  
**Code status:** No application code changed in this discovery commit.  
**Deployment status:** No staging or production service changed.  
**Cloud status:** Disabled; no external provider activation performed.

Next: complete read-only Docker-on-Mac discovery and identify the local Compose project locations for PENTAGON and Roy AI Gateway. Then add an opt-in local integration Compose overlay, implement the supervisor-native gateway provider, add mocked security tests, and run a synthetic end-to-end test on the Mac. Keep remote Railway staging as a separate smoke-test target. This architecture must remain portable to independently deployed services on different servers; no production deployment or external provider activation is included.
