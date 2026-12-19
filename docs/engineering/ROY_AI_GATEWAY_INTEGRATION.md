# PENTAGON — Roy AI Gateway Integration Architecture

**Status:** RC-aligned architecture and repository discovery complete; implementation not yet started  
**Branch:** feat/roy-ai-gateway-integration  
**Scope:** Local Docker integration on macOS first; independently deployable services for eventual multi-server production  
**Cloud inference:** Disabled unless separately approved  
**Production changes:** None

## 0. Source tree and branch lineage

The local Git evidence establishes the following:

- The primary repository checkout is `PENTAGON`, on `fix/p0-production-hardening` at local commit `e510320`. It has uncommitted changes to `compose.yaml` and untracked acceptance/remediation reports plus local OpenCode configuration. The local branch is eight commits behind `origin/fix/p0-production-hardening`. Preserve these changes.
- `PENTAGON-RC-LOCAL` is a linked Git worktree of that same repository, detached at `7287dd9a57cfab105a9e4a98fa3a2460b73c22a5`.
- The temporary OpenCode checkout `/private/var/folders/.../opencode/pentagon-rc` is another linked worktree of the same repository at the same commit, with branch `release/1.0.0-rc.1`.
- `/private/var/folders/.../opencode/pentagon-release` is another existing worktree at commit `2f0a33c`, branch `release/closure-evidence`.
- `PENTAGON_MASTER` is not a Git working tree.
- GitHub ancestry comparison shows the release candidate commit is 52 commits ahead of `main`. Remote `fix/p0-production-hardening` is 12 commits ahead of `main`; the release candidate and P0 branch have diverged from their shared `main` ancestor.
- The earlier `feat/roy-ai-gateway-integration` branch is documentation-only and based on `main`. To avoid implementing against the wrong application baseline, a separate `feat/roy-ai-gateway-integration-rc1` branch was created from the exact RC commit `7287dd9a57cfab105a9e4a98fa3a2460b73c22a5`. It currently adds this architecture document only.
- A bounded search of the Mac home directory did not locate a local `roy-ai-platform` or `roy-ai-gateway` checkout. The Railway deployment remains the only confirmed live gateway instance.

**Implementation base:** the RC-aligned branch above. Do not merge the P0 branch, rebase the RC, change the dirty primary checkout, reuse the temporary OpenCode worktree, or mutate either running PENTAGON environment as part of this integration discovery.

## 1. Architecture decision

PENTAGON will use Roy AI Gateway as its governed inference interface. The gateway remains a separate service; it is not embedded into PENTAGON or coupled to a single deployment platform.

The same application-level contract must work in three environments:

1. **Local integration:** PENTAGON and Roy AI Gateway run as separate Docker services on the Mac. This is the primary development and end-to-end testing environment.
2. **Railway staging:** Roy AI Gateway is already deployed on Railway. PENTAGON can run locally or in another staging runtime and call it over authenticated HTTPS for a separately controlled remote smoke test.
3. **Distributed production:** PENTAGON API, PENTAGON worker, Roy AI Gateway, model-serving infrastructure and databases may run on different servers or providers. They communicate through explicit service endpoints, private networking or authenticated TLS—not cross-host Docker networking.

Docker Compose is a local orchestration mechanism, not a production topology requirement. Service contracts, authentication, policy and telemetry must remain portable across all three environments.

## 2. Verified deployment and repository facts

### Roy AI Gateway on Railway

Railway inspection confirms:

- Project: ROY-AI-GATEWAY.
- Environment: staging.
- Service: roy-ai-gateway.
- Region: iad.
- Latest deployment: SUCCESS.
- Runtime: one replica online, zero recent failures, no active Railway warnings/criticals and no pending changes.
- Domain: https://roy-ai-gateway-staging.up.railway.app, routing to port 8080.
- Persistent volume: 500 MB mounted at /data.
- The service variable inventory includes PENTAGON_API_KEY. The connected Railway integration redacts variable values; key validity and correspondence to the policy configuration have not been established.

The Mac host reached the Railway gateway /health endpoint and received HTTP 200. This verifies host-to-gateway HTTPS health reachability only; it does not verify application authentication, chat completion, or connectivity from the PENTAGON worker container.

### PENTAGON on the Mac

The user reports that PENTAGON is run through Docker on macOS. The supplied discovery output shows two independent PENTAGON Compose projects running simultaneously:

- `pentagon-local` uses `/Users/apple/Downloads/Project Eagle/Pentagon/PENTAGON-RC-LOCAL/compose.yaml`, exposing web on loopback port 3000 and API on loopback port 8000. Its PostgreSQL 17 container is healthy.
- `pentagon-rc` uses a temporary OpenCode workspace at `/private/var/folders/.../opencode/pentagon-rc/compose.yaml`, exposing web on loopback port 3400 and API on loopback port 8400. Its PostgreSQL 17 container is healthy.
- The active terminal checkout is `PENTAGON-RC-LOCAL`, detached at `7287dd9`.
- `docker compose --profile worker ps --all` returned no worker container for the current checkout.
- The local Docker inventory contains no running Roy AI Gateway container. The only confirmed live gateway deployment is Railway staging.
- A separate `PENTAGON_MASTER/docker-compose.yml` exists. Its source revision and role have not yet been established.
- No worker-to-gateway authenticated request was tested.

Do not switch branches, delete containers, merge local source trees or assume that the temporary OpenCode checkout is authoritative. First compare the local repository HEADs, remotes, dirty state and worktree metadata.

The detached local checkout is not the GitHub feature branch named above. Do not assume it is safe to switch branches or overlay the integration work onto the release-candidate checkout without reconciling its base commit first.

### PENTAGON repository architecture (verified on main)

- compose.yaml defines the API, web, PostgreSQL, optional advisory worker and optional simulation worker.
- The advisory worker is opt-in under the worker profile.
- The worker currently uses PENTAGON_MODEL_BASE_URL and PENTAGON_MODEL_NAME for Ollama.
- pentagon/executor/provider.py implements an Ollama-specific chat adapter using /api/chat.
- pentagon/executor/isolation.py launches a disposable child with a sanitized environment and bounded Linux resource limits.
- The child receives task input and model endpoint configuration, but not the worker token or control-plane API URL. It currently performs the Ollama HTTP request itself.
- pentagon/executor/__main__.py removes PENTAGON_WORKER_TOKEN from the inherited process environment after loading settings.
- Existing usage telemetry records provider, model, prompt/completion tokens and latency at run completion.
- Workspace monthly budgets are token-unit limits, not a USD billing ledger.

The PENTAGON Compose worker is currently attached only to worker_plane, which is declared internal: true. This is appropriate for local network isolation and prevents direct internet egress.

### Roy AI Gateway repository architecture (verified on main)

- Gateway version: 0.3.0.
- OpenAI-compatible endpoints: POST /v1/chat/completions and GET /v1/models.
- Application identity is selected through a bearer API key.
- PENTAGON is already registered in application_policies.json.
- The current PENTAGON policy permits local/qwen2.5:0.5b, a 12,000-character prompt ceiling, 256 output tokens, 30 requests/hour and 150 requests/day.
- The current Qwen alias is connectivity-verified but not strict-quality-qualified.
- OpenAI and Anthropic adapters exist but are disabled by default.
- External inference requires explicit provider enablement, credentials, model ID, application allowlist and accepted data classification.
- External-provider streaming is rejected; no automatic cloud fallback exists.
- Audit records include application, model, status, latency and usage where available, but not prompt/response bodies.
- The current gateway Compose file expects external Docker networks named roy-ai-applications and roy-ai-inference-private, and mounts persistent gateway governance data.

## 3. Provider and credential boundary

The gateway key belongs exclusively to the trusted PENTAGON worker supervisor. It must not be passed to:

- Disposable child-process environment.
- Task payloads or model prompts.
- Logs, telemetry, test output or repository files.
- PENTAGON web/API clients or browser code.

Gateway mode should instantiate an OpenAI-compatible GatewayProvider in the trusted worker supervisor. It should not simply replace the Ollama URL in the disposable child or add a gateway bearer key to the child's environment.

The supervisor must:
- Use a fixed, trusted gateway base URL selected by deployment configuration.
- Call only POST /v1/chat/completions.
- Select only a model alias permitted by trusted configuration and gateway policy.
- Use non-streaming requests for the initial integration.
- Bound request and response sizes, connection/read timeouts and total execution time.
- Validate response shape, advisory schema, token usage and latency before submitting the result.
- Preserve current control-plane authorization, run leases, cancellation, retry, audit and token settlement.
- Never implement arbitrary URL fetching, general-purpose proxying, tools, or provider selection from task input.

The existing Ollama/disposable-child path must remain available as an explicit reversible mode until gateway mode passes regression and acceptance tests.

The current disposable child is a trusted-code process/resource boundary, not a hostile-code VM. It shares the worker container's network namespace. If PENTAGON later executes genuinely untrusted user code, place that execution in a separate container or network namespace with a narrower filesystem, identity and network policy.

## 4. Deployment mode A — Local integrated Docker environment

This is the immediate target.

Run PENTAGON and Roy AI Gateway as separate services on the Mac. Prefer separate Compose projects or an opt-in integration Compose overlay; do not make local integration the default production Compose configuration.

Target local topology:

- PENTAGON API and advisory worker communicate over the existing internal worker/control-plane network.
- PostgreSQL remains on its database-only network and is not reachable by the gateway or model runner.
- Roy AI Gateway joins a dedicated internal PENTAGON integration network so the trusted worker can reach it by Docker service DNS.
- The gateway joins a separate inference-only network shared with its model-serving backend (for example, local Ollama).
- The model-serving backend is not reachable from PENTAGON API, web or worker except through the gateway service contract.
- No gateway or model-server port is published to the LAN. Any optional developer port binds to 127.0.0.1 only.
- The PENTAGON worker receives no general internet egress in this local integrated profile.
- A dedicated local-only PENTAGON application key is used. It must differ from Railway staging and production credentials.
- Gateway secrets live in local secret files or an approved local secret store, not in Git.

The existing PENTAGON worker_plane is internal and can remain so. The gateway repository's Compose file currently references separate external application and inference networks. A local integration overlay must establish the shared worker-to-gateway network deliberately, while preserving database and model-backend segmentation. Do not weaken the base Compose file simply to make a test pass.

The integration overlay must be opt-in and reversible. It must not alter the Railway deployment or production settings.

## 5. Deployment mode B — Railway staging remote smoke test

Roy AI Gateway is already deployed on Railway staging at the HTTPS domain above. This remains useful for a separate remote integration smoke test after the local Docker integration works.

The PENTAGON worker is not currently running in the reported local Compose project, and worker-to-Railway authentication has not been tested. The existing worker_plane is internal. Do not enable broad internet egress for the worker just to reach Railway.

For the remote smoke test:
- Use an explicit staging configuration and a dedicated staging PENTAGON key.
- Require normal TLS certificate verification.
- Permit only the approved gateway destination and required API path through the test egress policy.
- Keep provider routes disabled and use synthetic, non-sensitive test content.
- Do not reuse the local-only key or production credentials.
- Do not change the live Railway gateway deployment merely to accommodate local Docker networking.

The Railway service domain is internet-reachable; it is not Railway private networking. If a private network path is introduced later, it must be configured and tested as a separate deployment choice.

## 6. Deployment mode C — Future multi-server production

Design every component as an independently deployable service:

- PENTAGON web/API control plane.
- PENTAGON advisory worker/supervisor.
- Roy AI Gateway.
- Model-serving backend(s).
- PostgreSQL and any supporting data stores.

For services on the same cloud or VPC, use the platform's private service networking and private DNS. For services on different providers or physical servers, use an authenticated private overlay/VPN or tightly restricted HTTPS ingress. Use TLS verification, application-level identity, environment-specific secrets, explicit allowlists, rate limits and service health/readiness checks.

Production network policy:
- Worker → PENTAGON control-plane API: allowed.
- Worker supervisor → Roy AI Gateway: allowed.
- Roy AI Gateway → approved model-serving backend: allowed.
- PENTAGON API/migrations → PostgreSQL: allowed.
- Web → PENTAGON API: allowed through the approved application ingress.
- Web, worker, gateway and model backend → database: denied unless explicitly required by a separate reviewed service contract.
- Model backend → public internet: denied by default unless an explicit provider route is approved.
- Database ports: never public.

Do not rely on Docker bridge networks, Compose service names, container_name, host.docker.internal or loopback addresses across different hosts. Use explicit per-environment service URLs and service discovery. Keep provider selection and data-classification policy centralised in Roy AI Gateway.

If a future deployment executes untrusted user code, move that execution out of the trusted worker supervisor's network namespace. Process-level resource limits alone do not provide hostile-code network isolation.

## 7. Policy and compatibility blockers

1. **Output limit mismatch:** PENTAGON's worker default is 1,024 output tokens; its current gateway policy is 256. Do not silently raise either value. Test representative synthetic advisory tasks, then explicitly approve a staging policy adjustment if required.
2. **Model quality:** local/qwen2.5:0.5b is connectivity-verified but not strict-quality-qualified. Treat it as a transport/integration test alias, not a quality-approved production model.
3. **Cloud routing:** OpenAI/Anthropic remain disabled. No cloud provider activation, key addition, model ID change or allowlist expansion is in this scope.
4. **Classification:** The gateway classification header is caller-attested, not content-aware DLP. Do not treat the header alone as proof that sensitive content is safe for external inference.
5. **Usage reconciliation:** Compare gateway token usage with PENTAGON per-run usage using a shared request/run correlation identifier. Do not sum duplicate telemetry as if it represented separate spend.

## 8. Implementation work packages

### WP0 — Local runtime and checkout discovery
- Identify the actual local PENTAGON and Roy AI Gateway repository paths.
- Inventory Docker Compose projects, containers, profiles, health, images, networks and volumes without printing environment values.
- Confirm the release-candidate commit and branch ancestry before rebasing or checking out the integration branch.
- Confirm local model-server availability and whether the gateway's governance volume is persistent.
- Do not restart, rebuild or mutate existing services during discovery.

### WP1 — Supervisor-native GatewayProvider
- Implement a GatewayProvider using the existing ModelProvider contract.
- Add explicit provider mode configuration: ollama or roy_ai_gateway.
- Keep the gateway credential in supervisor memory as a secret value; never inherit it into the child.
- Validate the fixed base URL, HTTPS requirements outside isolated local mode, model alias and response schema.
- Enforce bounded non-streaming HTTP, timeouts, cancellation and response size.
- Normalise provider/model/usage/latency into the existing PENTAGON result envelope.
- Preserve the Ollama path as a reversible fallback selected explicitly by configuration; never silently fail over between providers.

### WP2 — Gateway policy and configuration
- Add explicit gateway base URL, logical model alias, request timeout, output ceiling and secret settings.
- Ensure local, Railway staging and production configurations use distinct credentials and endpoints.
- Do not put secret values in .env.example, test fixtures, GitHub Actions logs or repository history.
- Keep model/provider choice out of user task payloads.
- Do not change the live Railway application policy until workload tests justify a separate approved change.

### WP3 — Local Compose integration overlay
- Add an opt-in local integration Compose file or equivalent repeatable overlay.
- Connect only the PENTAGON worker/control-plane path and the local gateway through the dedicated internal integration network.
- Keep PostgreSQL isolated and the gateway/model backend on a separate inference network.
- Do not publish gateway or model-server ports to the LAN.
- Ensure the worker's local integrated profile has no general internet egress.
- Use a dedicated local PENTAGON application identity and persistent local governance data.
- Keep base Compose and production configuration unchanged.

### WP4 — Test and assurance
- Unit-test request construction, fixed endpoint enforcement, payload bounds, secret non-disclosure, response validation and usage extraction.
- Mock-test authentication failure, policy rejection, rate limits, timeouts, malformed JSON, missing usage and oversized responses.
- Test that the disposable child does not receive the gateway key, worker credential, control-plane headers or provider credentials.
- Test local Docker service DNS and that only the intended services can reach the gateway.
- Test that the local profile does not grant general internet egress to the worker.
- Test Ollama-mode regression, worker leases, cancellation, retries and result settlement.
- Run the full PENTAGON test suite and CI on the integration branch.

### WP5 — Staging and distributed deployment validation
- Run synthetic end-to-end inference against the local Docker gateway first.
- Then perform a separately controlled HTTPS smoke test against Railway staging.
- Reconcile usage events between gateway and PENTAGON.
- Document per-environment service URLs, secrets, network allowlists, health checks and rollback.
- Validate the same application contract with services separated across hosts before production rollout.

## 9. Acceptance gates

Local integration is accepted only when:
- The gateway is called by the trusted supervisor, not by a child that has access to the gateway key.
- The PENTAGON application identity is correctly recognised by the gateway.
- The local gateway is reachable only on the intended internal Docker network.
- PostgreSQL and model-serving backend isolation remain intact.
- No cloud provider route is enabled and no automatic cloud fallback exists.
- Request and response sizes, timeout, cancellation and usage are validated.
- Existing PENTAGON approval, workspace scope, lease, cancellation, audit and accounting tests pass.
- The Ollama path remains available as an explicit rollback mode.
- Local end-to-end smoke tests pass using synthetic data.

Remote staging acceptance additionally requires:
- HTTPS certificate verification.
- A distinct staging credential.
- Successful authenticated Chat Completions request through the Railway staging endpoint.
- No broad or unreviewed outbound access from the worker.
- No production credentials, provider activation or production deployment.

Distributed production readiness additionally requires:
- Explicit service discovery and authenticated service-to-service communication across hosts.
- Network policies limiting each service to its approved dependencies.
- Private database and model-serving paths.
- Environment-specific secrets and documented rotation.
- Observability with correlation IDs and reconciled usage.
- A tested rollback and failure-isolation strategy.

## 10. Current status and next action

**Railway gateway:** Staging deployment online in iad; one replica; zero recent failures; no pending changes.  
**Mac host reachability:** Gateway /health returned HTTP 200.  
**PENTAGON local workers:** No worker container is present in the supplied output. Two PENTAGON Compose projects are running (`pentagon-local` and temporary `pentagon-rc`).  
**Local Git checkout:** `PENTAGON-RC-LOCAL` is detached at 7287dd9; `PENTAGON_MASTER` and the separate `PENTAGON` checkout still require comparison.  
**Local Roy AI Gateway:** No gateway container appears in the Docker inventory; Railway staging is currently the deployed gateway.  
**Application code:** No integration code changed.  
**Infrastructure:** No containers restarted, networks changed, secrets rotated or Railway services modified.  
**Cloud providers:** Disabled.

Next action: compare the local `PENTAGON`, `PENTAGON-RC-LOCAL`, and `PENTAGON_MASTER` Git states; locate the local `roy-ai-platform` checkout and its Compose configuration. Choose one canonical integration worktree without changing either running PENTAGON environment. Reconcile the detached PENTAGON release-candidate commit with the feature branch before code changes. Then implement the opt-in local integration overlay and GatewayProvider, test all services together on the Mac, and retain Railway staging as a separate remote smoke-test target. Keep the architecture portable to independent servers.
