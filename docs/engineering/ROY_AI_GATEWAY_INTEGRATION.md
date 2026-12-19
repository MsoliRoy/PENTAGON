# PENTAGON — Roy AI Gateway Integration Architecture

**Status:** Initial RC-aligned implementation committed; local Docker execution and CI validation pending  
**Branch:** feat/roy-ai-gateway-integration-rc1  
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
- The earlier `feat/roy-ai-gateway-integration` branch is documentation-only and based on `main`. The implementation branch `feat/roy-ai-gateway-integration-rc1` is based on exact RC commit `7287dd9a57cfab105a9e4a98fa3a2460b73c22a5`.
- The user created a clean worktree for `feat/roy-ai-gateway-integration-rc1` and cloned `MsoliRoy/roy-ai-platform` into the sibling directory `Project Eagle/roy-ai-platform`.
- The integration branch now contains a supervisor-native `GatewayProvider`, explicit provider/secret/model settings, mocked provider and settings tests, a disposable-child secret non-inheritance assertion, and an opt-in standalone local integration Compose file plus local-only credential-generation script.
- The local Gateway container has not yet been started. The only confirmed deployed Gateway remains Railway staging.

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

Run the new PENTAGON worker and Roy AI Gateway as a separate integration Compose project on the Mac, while reusing the already-running `pentagon-local` API/control plane and its existing workspace database. This avoids recreating the API/web/database services, taking over their host ports or copying their database volume. Do not make local integration the default production Compose configuration.

Target local topology:

- The integration worker attaches to the existing `pentagon-local_worker_plane` network and reaches the already-running API through its Compose DNS alias `api`.
- The integration worker also attaches to a new internal `gateway_peer` network. The PENTAGON API, web and database are not attached to that peer network.
- Roy AI Gateway joins only `gateway_peer` and a separate internal `gateway_inference` network.
- Local Ollama joins only `gateway_inference`; it is not reachable from the PENTAGON worker, API or web.
- PostgreSQL remains on its existing database-only network and is not reachable by the gateway or model runner.
- No gateway or model-server port is published to the LAN. Any optional developer port binds to 127.0.0.1 only.
- The PENTAGON worker receives no general internet egress in this local integrated profile.
- A dedicated local-only PENTAGON application key is used. It must differ from Railway staging and production credentials.
- Gateway secrets live in local secret files or an approved local secret store, not in Git.

The existing `pentagon-local_worker_plane` is internal and is reused as an external network by the standalone integration Compose project. The new worker joins this network plus `gateway_peer`; the existing PENTAGON API is not given access to the gateway peer. The local Gateway is built from the sibling `roy-ai-platform/gateway` source checkout and receives a distinct set of local-only application keys. A one-shot model-bootstrap service is the only integration component temporarily attached to a non-internal egress network; it downloads the local Ollama model and exits. The long-running worker, gateway and Ollama services remain on internal networks with no general internet egress.

The integration Compose file is standalone and opt-in. It starts only the worker, gateway and model backend; it does not recreate or reconfigure the running PENTAGON API, web or database. It must not alter the Railway deployment or production settings.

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
- Completed: compared `PENTAGON`, `PENTAGON-RC-LOCAL`, the temporary OpenCode worktrees and `PENTAGON_MASTER`.
- Completed: established the RC-aligned integration worktree and cloned the Gateway repository beside it.
- Remaining: verify the API network alias and health from the new integration worker's network; inspect the local model volume after bootstrap.
- Preserve the existing P0 dirty checkout and both running PENTAGON environments.

### WP1 — Supervisor-native GatewayProvider
- Implemented on the RC-aligned branch: OpenAI-compatible Chat Completions adapter using the existing ModelProvider interface.
- Implemented: explicit `ollama` / `roy_ai_gateway` mode, dedicated `SecretStr` gateway key, fixed chat path, current PENTAGON allowlisted alias, non-streaming request and 256-token gateway ceiling.
- Implemented: response/schema and usage validation, prompt limit enforcement, redaction, timeout/status mapping and normalized provider/model/usage/latency result fields.
- Implemented: supervisor selects GatewayProvider directly; it removes gateway and worker tokens from the inherited environment. Gateway mode does not pass the credential to the disposable child.
- Remaining: execute tests and inspect HTTP response-size behavior under live local Gateway responses.

### WP2 — Gateway policy and configuration
- Implemented: gateway endpoint, secret, provider mode, alias and output ceiling settings; remote gateway URLs require HTTPS, while local single-label Docker service names may use HTTP.
- Implemented: gateway mode rejects missing credentials and model aliases outside the current explicit PENTAGON allowlist.
- Implemented: empty optional gateway credentials remain valid in the default Ollama mode.
- Local credential script generates distinct random app/admin keys into an ignored mode-0600 file; the worker token is left blank for controlled workspace-specific provisioning.
- No Railway variable, application policy, provider switch or production secret has been changed.

### WP3 — Local Compose integration overlay
- Implemented: standalone `compose.gateway-integration.yaml` that starts only a new worker, local Gateway and local Ollama; existing API/web/database services are not recreated.
- Implemented: worker uses the existing `pentagon-local_worker_plane` external network plus an internal Gateway peer network; Gateway and Ollama share a separate internal inference network.
- Implemented: no Gateway/Ollama ports are published; model download is performed by a one-shot bootstrap service with temporary egress.
- Implemented: local-only key-generation script; `.env.gateway.local` is ignored by Git.
- Remaining: validate Compose config against the actual Mac Docker Engine and confirm the `api` DNS alias is available on `pentagon-local_worker_plane`.

### WP4 — Test and assurance
- Added mocked tests for the GatewayProvider success contract, auth/policy/rate-limit/upstream status mapping, prompt bounds and missing usage metadata.
- Added settings tests for required key, allowlisted alias, internal HTTP, remote HTTPS, and Ollama-mode empty-key compatibility.
- Extended disposable-child tests to assert the Gateway key is not inherited.
- Pending: CI execution, Docker Compose config validation, live local network isolation, model inference, worker lease/cancellation regression and usage reconciliation.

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
**PENTAGON local runtime:** `pentagon-local` and `pentagon-rc` remain running; neither has an advisory worker container.  
**Source lineage:** Compared all local trees. The RC worktrees are at `7287dd9`; P0 hardening is divergent and the primary P0 checkout has uncommitted changes. `PENTAGON_MASTER` is not a Git repository.  
**Integration workspace:** Clean worktree created on `feat/roy-ai-gateway-integration-rc1`; the sibling `roy-ai-platform` repository is cloned.  
**Application code:** GatewayProvider, settings, supervisor selection, failure mapping, unit tests and local Compose integration committed.  
**CI:** Latest run #652: backend lint, PENTAGON test suite, Mesa worker tests, base Compose validation and API image build have passed; Mesa worker image build is in progress. Frontend dependency install, type-check and production build have passed. The integration-specific Compose file has not yet been executed on the Mac.  
**Local integration:** Gateway/Ollama/worker containers have not been started. The integration reuses the existing PENTAGON worker network and does not recreate API, web or database services.  
**Infrastructure:** No existing containers restarted, existing networks changed, secrets rotated or Railway services modified.  
**Cloud providers:** Disabled.

Next action: complete the latest CI run and repair any backend lint/test failures. On the Mac, run `bash scripts/setup-local-gateway-integration.sh`, add a dedicated worker token scoped to a synthetic test workspace, then validate the external worker network and API DNS alias. Start Ollama and perform the one-shot model bootstrap. Start the integration worker only after confirming its workspace has no live or production jobs. Run local Gateway inference first; Railway staging remains a separate remote smoke-test target. Keep the same service contract portable to independent servers.
