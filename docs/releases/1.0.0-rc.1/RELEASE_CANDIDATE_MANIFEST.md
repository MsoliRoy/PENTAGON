# PENTAGON 1.0.0-rc.1 — Release Candidate Manifest

**Candidate status:** HOLD — candidate CI passed; release acceptance incomplete  
**Candidate branch:** `release/1.0.0-rc.1`  
**Validated candidate commit:** `1c7e9d3499c56a8fe3e996e260ed271db4ccc8d2`  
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

## 2. Candidate-head CI evidence

Full GitHub Actions CI passed on the exact validated candidate commit:

| Workflow | Run ID | Result |
|---|---:|---|
| PENTAGON CI — web | `50043889854` | Success |
| PENTAGON CI — backend | `50043889854` | Success |

Validated stages include:

- Agent configuration JSON validation.
- Frontend dependency installation, type-check and production build.
- Pinned backend dependency installation.
- Restricted application database-role bootstrap.
- Migration validation, backend lint and backend tests.
- Mesa worker package installation and tests.
- Development and production Docker Compose configuration validation.
- API, isolated Mesa worker and command-centre image builds.
- Isolated Compose stack startup.
- API readiness and command-centre health checks.
- Clean Compose shutdown and CI cleanup.

Run evidence: https://github.com/MsoliRoy/PENTAGON/actions/runs/50043889854

CI success closes the candidate-head CI gate only. It does not substitute for independent security review, user-journey acceptance, operational acceptance or penetration testing.

## 3. Component CI evidence

| Increment | Commit | Workflow run | Result |
|---|---|---:|---|
| P0 hardening | `404384331bcd0ef40e4c4e8a965435b0a00c45b5` | `50035193370` | Success |
| Read-only connectors | `995a760259d51b246f2153928b98c4dba2e04477` | `50040265026` | Success |
| Executive Desk | `dec60f3bc31a5c2b3a1bcc3dbfd96c55c576afbd` | `50038083185` | Success |

## 4. Mandatory blockers — do not release while open

1. **Independent security/database review of P0 hardening.** PR #21 has no independent review submission or review threads recorded at the latest check. Scope includes database-role bootstrap, runtime/migrator separation, tenant RBAC, production configuration and audit controls.
2. **Independent connector security review.** PR #23 has no independent review submission or review threads recorded at the latest check. Review must cover GitHub App credential handling, explicit workspace binding, repository allowlist, provider scopes, OXCART tenant mapping, response bounds and audit evidence.
3. **Dependency integration.** PRs #21–#24 remain open and have not been merged into the authoritative integration line. PR #24 is stacked on the connector branch. The release snapshot does not prove those PRs have been formally accepted.
4. **User-journey acceptance.** Verify permitted and denied roles, workspace switching, objective creation, approvals, audit traceability, integration evidence and error/empty states.
5. **Operational readiness.** Verify TLS, production secrets delivery, rate limiting and credential-stuffing controls, monitoring/alerting, off-host encrypted backups and successful restore.
6. **Worker isolation and penetration testing.** Arbitrary tool/code execution remains prohibited until an isolated runtime is independently assessed. Complete independent penetration testing and close or formally accept findings.
7. **Operator acceptance.** Complete installed OpenCode/Claude permission-precedence smoke tests and document results.

## 5. Release gates

- **RC assembly:** complete.
- **Candidate-head CI:** PASS on `1c7e9d3499c56a8fe3e996e260ed271db4ccc8d2`, run `50043889854`.
- **Security acceptance:** blocked pending independent review of PRs #21 and #23.
- **Dependency integration:** pending formal acceptance and integration of PRs #21–#24 into the authoritative integration line.
- **User-journey acceptance:** pending.
- **Operational acceptance:** pending infrastructure, backup/restore, monitoring, TLS and penetration-test evidence.
- **Release authorisation:** not granted.

## 6. Release discipline

- Keep `main` unchanged until all mandatory gates pass and the final release PR is approved.
- Do not squash dependent integration commits where doing so would obscure the reviewed dependency chain.
- Do not enable live connector credentials or autonomous execution as part of RC acceptance.
- Any change after candidate validation invalidates the relevant evidence and requires the affected gates to be rerun.
- Record the exact final commit SHA, workflow run IDs, review approvals, migration state and residual-risk register before promoting this candidate.

**Current verdict:** candidate-head CI passed; NOT READY FOR PRODUCTION and NOT APPROVED FOR RELEASE.
