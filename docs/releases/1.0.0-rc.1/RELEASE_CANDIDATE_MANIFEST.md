# PENTAGON 1.0.0-rc.1 — Release Candidate Manifest

**Candidate status:** HOLD — integration candidate assembled; release acceptance incomplete  
**Candidate branch:** `release/1.0.0-rc.1`  
**Candidate base:** Executive Desk integration head `dec60f3bc31a5c2b3a1bcc3dbfd96c55c576afbd`  
**Canonical main baseline:** `57bd533996ad03aff6cda30d23cdbdcb8efdb862`  
**Prepared:** 17 December 2026  
**Production deployment:** Not authorised

## 1. Candidate scope

This candidate assembles the reconciled PENTAGON platform increments:

- Existing main baseline and Mesa/Foresight runtime.
- Engineering Intelligence and corrected telemetry coverage.
- Engineering operating standards and agent/tool policy configuration.
- General AI Cabinet and General Intelligence Index specifications.
- P0 API, database-role, tenant/RBAC, migration and production-configuration hardening.
- Audit correlation and integration registry migrations.
- Read-only GitHub App and OXCART connector evidence surfaces, with workspace binding and no live credentials.
- Executive Desk / My Desk objective intake, limited to the existing `objective.create` permission.
- Ecosystem architecture, connector gates and Executive Desk product blueprint.

The candidate is an integration snapshot. It is not a production certification and does not authorise live credentials, real client data, autonomous tool grants or consequential cross-system writes.

## 2. CI evidence captured

The following exact candidate component heads had successful GitHub Actions runs at assembly time:

| Increment | Commit | Workflow run | Result |
|---|---|---:|---|
| P0 hardening | `404384331bcd0ef40e4c4e8a965435b0a00c45b5` | `50035193370` | Success |
| Read-only connectors | `995a760259d51b246f2153928b98c4dba2e04477` | `50040265026` | Success |
| Executive Desk | `dec60f3bc31a5c2b3a1bcc3dbfd96c55c576afbd` | `50038083185` | Success |

These are component-branch workflow results. A fresh full CI run on the assembled release branch is still required; component CI is not a substitute for candidate-head CI.

## 3. Mandatory blockers — do not release while open

1. **Independent security/database review of P0 hardening.** PR #21 has no independent review submission or review threads recorded. Scope includes database-role bootstrap, runtime/migrator separation, tenant RBAC, production configuration and audit controls.
2. **Independent connector security review.** PR #23 has no independent review submission or review threads recorded. Review must cover GitHub App credential handling, explicit workspace binding, repository allowlist, provider scopes, OXCART tenant mapping, response bounds and audit evidence.
3. **Dependency integration.** PRs #21–#24 remain open and have not been merged into the authoritative integration line. PR #24 is stacked on the connector branch. The release snapshot must not be treated as proof those PRs have been accepted.
4. **Full candidate-head CI.** Run all required CI on this exact release branch after assembly, including backend, migration, tenant/RLS/RBAC, Mesa, frontend, production Compose, image builds, startup and health checks.
5. **User-journey acceptance.** Verify permitted and denied roles, workspace switching, objective creation, approvals, audit traceability, integration evidence and error/empty states.
6. **Operational readiness.** Verify TLS, production secrets delivery, rate limiting and credential-stuffing controls, monitoring/alerting, off-host encrypted backups and successful restore.
7. **Worker isolation and penetration testing.** Arbitrary tool/code execution remains prohibited until an isolated runtime is independently assessed. Complete independent penetration testing and close or formally accept findings.
8. **Operator acceptance.** Complete installed OpenCode/Claude permission-precedence smoke tests and document results.

## 4. Release gates

- **RC assembly:** complete — this branch records the integrated code and architecture/product documents.
- **Security acceptance:** blocked pending independent review of PRs #21 and #23.
- **Candidate validation:** pending fresh CI and end-to-end acceptance on this branch.
- **Operational acceptance:** pending infrastructure, backup/restore, monitoring, TLS and penetration-test evidence.
- **Release authorisation:** not granted.

## 5. Release discipline

- Keep `main` unchanged until all mandatory gates pass and the final release PR is approved.
- Do not squash dependent integration commits where doing so would obscure the reviewed dependency chain.
- Do not enable live connector credentials or autonomous execution as part of RC acceptance.
- Any change after candidate validation invalidates the relevant evidence and requires the affected gates to be rerun.
- Record the exact final commit SHA, workflow run IDs, review approvals, migration state and residual-risk register before promoting this candidate.

**Current verdict:** assembled release candidate snapshot; NOT READY FOR PRODUCTION and NOT APPROVED FOR RELEASE.
