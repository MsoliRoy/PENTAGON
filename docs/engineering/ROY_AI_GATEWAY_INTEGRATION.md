# Roy AI Gateway Integration — PENTAGON

**Status:** Repository discovery complete; Railway staging gateway verified; local Docker runtime discovery and implementation remain  
**Target branch:** `feat/roy-ai-gateway-integration`  
**Repositories:** `MsoliRoy/PENTAGON`, `MsoliRoy/roy-ai-platform`  
**Deployment scope:** Staging only  
**External providers:** Disabled unless separately approved

## 1. Executive finding

PENTAGON already has a provider abstraction and an isolated advisory execution path. The current provider implementation is Ollama-specific. Roy AI Gateway 0.3.0 exposes an OpenAI-compatible `POST /v1/chat/completions` interface and already has a registered `PENTAGON` application identity.

The integration is feasible without redesigning the PENTAGON run-control plane. The key engineering constraint is credential separation: the long-lived worker supervisor may hold a dedicated gateway credential, but the disposable child process must not receive that credential, the PENTAGON worker credential, or the control-plane API credential. A supervisor-mediated inference bridge is required before using the gateway from the child execution boundary.

Railway runtime discovery confirms that `ROY-AI-GATEWAY` has a live `staging` environment. The `roy-ai-gateway` service is online in `iad` with one running replica, zero recent failures, no active Railway warnings/criticals, and no pending Railway changes. Its Railway service domain is `roy-ai-gateway-staging.up.railway.app`, routing to container port `8080`. The service has a 500 MB persistent governance volume mounted at `/data`. The Railway variable-name inventory includes `PENTAGON_API_KEY`, but the connected Railway integration redacts values; key non-emptiness, validity and correspondence to the PENTAGON application policy have not been verified. PENTAGON itself runs in Docker on the user's Mac, not as a Railway service. Container health, local Compose project, worker status and outbound reachability from the Mac remain to be verified.

## 2. Repository evidence

### PENTAGON

Verified on `main`:

- `compose.yaml` defines the API, web, PostgreSQL, optional advisory worker and optional simulation worker.
- The advisory worker is opt-in under the `worker` Compose profile.
- The worker currently uses `PENTAGON_MODEL_BASE_URL` and `PENTAGON_MODEL_NAME` to configure Ollama.
- `pentagon/executor/provider.py` implements an Ollama-specific chat adapter using `/api/chat`.
- `pentagon/executor/isolation.py` launches a disposable child with a sanitized environment and bounded Linux resource limits.
- The child receives only model endpoint configuration and task input; it does not receive the worker token or control-plane API URL.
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
| Runtime | No connected host inspection available through repository access | Require read-only SV1 runtime checks before staging network/deployment changes |

## 4. Required target design

1. PENTAGON worker supervisor authenticates to the PENTAGON control plane exactly as it does today.
2. The supervisor owns a separate, PENTAGON-specific Roy AI Gateway credential loaded from a protected runtime secret.
3. The disposable child sends a bounded inference request to a supervisor-mediated local IPC bridge. The child receives neither the gateway credential nor the control-plane credential/API URL.
4. The supervisor validates the request shape, fixed endpoint, model alias allowlist, size limits and data-classification policy before making the gateway request.
5. The supervisor calls the fixed Railway HTTPS endpoint (`https://roy-ai-gateway-staging.up.railway.app`) using the PENTAGON application identity and a bearer credential held only by the supervisor.
6. Gateway response content and usage metadata are returned to the child over the bounded IPC channel; the child validates the strict advisory schema and emits the existing result envelope.
7. The supervisor submits the accepted result through the existing PENTAGON control-plane client.
8. Existing approval, workspace scope, run leases, cancellation, retry, audit and token settlement remain authoritative.

The IPC bridge must not become a general-purpose HTTP proxy. It must expose only the fixed inference operation, fixed gateway destination, bounded payload, explicit model alias allowlist and non-streaming request contract.

## 5. Network and transport design

The deployment topology is split across two environments:

- PENTAGON advisory worker and disposable child run in Docker on the user's Mac.
- Roy AI Gateway runs as a Railway service in the `ROY-AI-GATEWAY` project's `staging` environment, in region `iad`.

Use the Railway-generated HTTPS service domain from the Mac container:

- Base URL: `https://roy-ai-gateway-staging.up.railway.app`
- Chat Completions path: `/v1/chat/completions`
- Models path, for discovery only: `/v1/models`

The Mac Docker container must use outbound HTTPS over the host's internet connection. Do not configure Railway private DNS names, `*.railway.internal`, Docker cross-host bridge networks, `host.docker.internal` as the gateway address, or a second gateway container on the Mac. The Railway private service network is not the transport between a locally hosted Mac container and a Railway service.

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

### WP1 — Supervisor-mediated inference bridge
- Add a bounded local IPC request/response protocol.
- Keep gateway credentials exclusively in supervisor memory.
- Validate JSON shape, body size, model alias and non-streaming mode.
- Restrict destination to the single configured Railway HTTPS origin and fixed API path.
- Enforce connection/read timeouts and bounded response size.
- Close the IPC listener and client connections on cancellation/shutdown.
- Never log prompt, response, bearer credential or secret values.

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

### WP4 — Network and staging deployment
- Verify the actual staging Compose project and Docker networks.
- Create the dedicated network only in staging.
- Attach only the worker and gateway to the dedicated network.
- Confirm the gateway remains host-loopback-bound and Ollama remains unpublished.
- Keep production Compose and production credentials unchanged.

### WP5 — Tests and acceptance
- Unit-test IPC framing, payload bounds, request allowlist, credential non-disclosure and shutdown.
- Mock-test gateway request/response, auth rejection, rate limits, timeouts, malformed JSON and missing usage.
- Test that the child environment contains no worker token, control-plane URL, gateway key or provider key.
- Test that no request can select an arbitrary destination or provider.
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
**Runtime status:** Not yet verified.  
**Code status:** No application code changed in this discovery commit.  
**Deployment status:** No staging or production service changed.  
**Cloud status:** Disabled; no external provider activation performed.

Next: complete read-only Docker-on-Mac discovery, verify authenticated HTTPS connectivity to the existing Railway staging gateway, and confirm the PENTAGON key/policy contract. Then implement WP1–WP3 on this feature branch, add mocked tests, and run a synthetic end-to-end staging test without changing the Railway deployment or enabling cloud providers.
