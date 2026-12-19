# PENTAGON — Connector Security Review (PR #23 / PR #29)

**Status:** Adversarial source review (AI) — not an independent human approval.
**Scope:** `integration/secure-connectors-2026` @ `995a760`; `release/1.0.0-rc.1` @ `30a5b9a`.
**Reviewer:** Security-review agent (AI). **Independent human review still required.**

## Summary

PR #23 is a well-constructed, defense-in-depth, read-only integration. Both
connectors are genuinely read-only with strong fail-closed token/scope
assertions, bounded I/O, disabled redirects and proxy inheritance, sanitised
errors, strict response schemas, and solid RBAC/RLS/MFA gating.

The material defect is in the **release candidate**: the GitHub workspace-binding
(PR #29) — the mechanism the connector's own documentation names as the tenant
boundary — is absent from `release/1.0.0-rc.1`, leaving a cross-workspace read
path (CONN-01).

## Findings

### CONN-01 — High — GitHub App connector is not bound to a single workspace in the release candidate

- **Component:** `pentagon/integrations/router.py` (RC) `get_github_connection_status`, `list_github_pull_requests`, `list_github_workflow_runs`; `pentagon/core/config.py` `Settings.pentagon_github_configured`.
- **Evidence:** RC `config.py` has no `pentagon_github_workspace_id`; `pentagon_github_configured` requires only app/installation IDs, private key and a non-empty allowlist. RC `router.py` has no `_require_github_workspace`. The integration branch adds exactly this (commits `113752b`, `00108fe`, `0312bb2`, `3da774e`, `48c1809`, `408a077`, `410d4ca`, `995a760`).
- **Attack path:** a workspace owner/admin in any organisation creates a `github-readonly` registry record (the `_require_active_boundary` gate only checks non-null `service_identity`/`secret_reference` strings) and reads allowlisted-repository PR/workflow metadata through the shared server-side GitHub App identity — a tenant never approved for the integration.
- **Impact:** cross-workspace/cross-organisation confidentiality breach (PR titles, branches, workflow conclusions). The RC status route also leaks the allowlist contents.
- **Recommendation:** cherry-pick `a77d744…995a760`; require `PENTAGON_GITHUB_WORKSPACE_ID` in `pentagon_github_configured`; call `_require_github_workspace` on all three GitHub routes.
- **Regression test:** `tests/unit/test_github_workspace_binding.py` + integration test asserting a non-bound workspace receives 404 on status/PRs/workflow-runs.

### CONN-02 — Medium — OXCART `tenant_id`/`organisation_id` not checked against an approved mapping

- **Component:** `pentagon/integrations/oxcart_client.py` `read_evidence`; `oxcart_schemas.py` `OxcartOverviewRead`.
- **Evidence:** `tenant_id`/`organisation_id` validated only for UUID shape; never compared to an expected value; no mapping config exists.
- **Attack path:** a misconfigured/shared OXCART service identity or provider-side bug returns a different tenant's overview, which PENTAGON accepts and audits as its own.
- **Recommendation:** add `PENTAGON_OXCART_EXPECTED_TENANT_ID`/`_ORGANISATION_ID` and fail closed on mismatch before returning/auditing.
- **Regression test:** mismatched `tenant_id` overview fails closed.

### CONN-03 — Low — Registry "active boundary" is a decorative credential gate

- **Component:** `pentagon/integrations/router.py` `_require_active_boundary`, `update_integration`.
- **Evidence:** `service_identity`/`secret_reference` are user-supplied strings never dereferenced; the docs state the secret reference is governance metadata only.
- **Impact:** false assurance; in the RC (without CONN-01) this trivially-satisfiable record is the only per-workspace control before the shared GitHub identity.
- **Recommendation:** validate `secret_reference` against the secret manager before `active`, or replace with an out-of-band "operator-approved" boolean; document that the env workspace binding + RBAC are the real controls.

### CONN-04 — Low — GitHub client has no rate-limit / `Retry-After` handling

- **Component:** `pentagon/integrations/github_client.py` `_json_response`, `_get`.
- **Evidence:** every non-200 becomes `GitHubUpstreamUnavailable` → 502; `403`/`429`/`Retry-After`/`X-RateLimit-*` not distinguished.
- **Impact:** operational only; repeated reads can exhaust the installation rate budget.
- **Recommendation:** distinguish `403`/`429`, propagate `Retry-After`, add bounded backoff, deploy a platform rate limiter.

### CONN-05 — Informational — Provider-read audit uses a random `resource_id`

- **Component:** `pentagon/integrations/router.py` `_audit_github_read`, `read_oxcart_evidence`.
- **Evidence:** `resource_id=uuid4()` is not resolvable to a stable resource.
- **Recommendation:** use canonical `owner/repo` (or deterministic hash) for `resource_id`.

## Verified controls (sound)

- GitHub App JWT (RS256, `iss=app_id`, exp ≤ 8m); numeric ID validation.
- Allowlist-before-network (`_require_allowed_repository` before any I/O); path canonicalisation rejects `..`/empty segments.
- Read-only assertion on the installation token; per-repository `pull_requests:read` / `actions:read`.
- Credential handling: `repr=False`, `SecretStr`, no logging of secrets.
- `follow_redirects=False`, `trust_env=False` (both clients).
- Response bounds (token 64 KiB, resource 1 MiB) via streaming; timeouts 2–30 s.
- Error sanitisation (fixed strings, no upstream body propagation).
- OXCART scope/contract: `Bearer`, expiry 15–300 s, `oxcart_at_` prefix, exact 3-scope set, `extra="forbid"` schemas, in-memory token cache, single 401 retry, HTTPS origin enforced.
- OXCART workspace binding present in both branches (`_require_oxcart_workspace`).
- `integration_records` FORCE RLS with org/workspace policy (migration `0015`); org/workspace membership + linkage verified in `resolve_request_context`.
- `integration.github.read`/`integration.oxcart.read` workspace-scoped to owner/admin; recent-MFA required for these and `integration.manage` under production step-up.
- Web proxy forwards only whitelisted paths; backend independently re-validates allowlist and permission.

## Not executed / not verifiable

- No tests run, no live network calls, no credentials used (per constraints).
- Deployed GitHub App's actual installation permission set not runtime-verified.
- OXCART provider side (its PR #63 / Stage 3 tenant-RLS) not reviewed.
- Secret-injection path in `apps/api/Dockerfile` not inspected.
- SSRF against OXCART `base_url` assessed statically only (config-supplied, not request-supplied).
- The 14 RC-only commits were not individually reviewed for connector regressions.
