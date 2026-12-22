# PENTAGON 1.0.0-rc.1 — Release Candidate Manifest

**Candidate status:** HOLD — security remediation integrated; independent review deferred by owner decision; operational acceptance incomplete  
**Candidate branch:** `release/1.0.0-rc.1`  
**Validated application code commit:** `b117bf6` (integrated remediation head)  
**Canonical main baseline:** `57bd533996ad03aff6cda30d23cdbdcb8efdb862`  
**Prepared:** 19 December 2026  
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

Full GitHub Actions CI passed on the application code commit `7287dd9a57cfab105a9e4a98fa3a2460b73c22a5`:

| Workflow | Run ID | Result |
|---|---:|---|
| PENTAGON CI — web | `50492914643` | Success |
| PENTAGON CI — backend | `50492914643` | Success |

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

Run evidence: https://github.com/MsoliRoy/PENTAGON/actions/runs/50492914643

CI success closes the candidate-head CI gate only. It does not substitute for independent security review, user-journey acceptance, operational acceptance or penetration testing.

## 3. Component CI evidence

| Increment | Commit | Workflow run | Result |
|---|---|---:|---|
| P0 hardening | `404384331bcd0ef40e4c4e8a965435b0a00c45b5` | `50035193370` | Success |
| Read-only connectors | `995a760259d51b246f2153928b98c4dba2e04477` | `50040265026` | Success |
| Executive Desk | `dec60f3bc31a5c2b3a1bcc3dbfd96c55c576afbd` | `50038083185` | Success |

## 4. Mandatory blockers — do not release while open

1. **Independent security/database review of P0 hardening (PR #21).** DEFERRED by owner decision on 19 December 2026 — no eligible independent reviewer is currently available. An AI adversarial assessment (`PENTAGON_P0_SECURITY_REVIEW.md`) found no Critical/High; the Medium password-hash item is risk-accepted. This gate is NOT marked passed.
2. **Independent connector security review (PR #23).** DEFERRED by owner decision — no eligible independent reviewer. The AI adversarial assessment (`PENTAGON_CONNECTOR_SECURITY_REVIEW.md`) found one High (workspace binding), now fixed. NOT marked passed.
3. **Dependency integration.** The workspace-isolation and security-remediation increments are now merged into `release/1.0.0-rc.1` (head `b117bf6`). PRs #21–#24 remain open as GitHub PRs pending the deferred human review.
4. **User-journey acceptance.** Operator-reported local sign-in and interactive application use passed on 19 December 2026. The full acceptance matrix (roles, denial, workspace switching, approvals, audit, integration evidence, error/empty states) remains outstanding.
5. **Operational readiness.** Verify TLS, production secrets delivery, rate limiting and credential-stuffing controls, monitoring/alerting, off-host encrypted backups and successful restore.
6. **Worker isolation and penetration testing.** Arbitrary tool/code execution remains prohibited until an isolated runtime is independently assessed. Complete independent penetration testing and close or formally accept findings.
7. **Operator acceptance.** Complete installed OpenCode/Claude permission-precedence smoke tests and document results.

## 5. Release gates

- **RC assembly:** complete.
- **Candidate-head CI:** PRIOR pass on `1c7e9d3499c56a8fe3e996e260ed271db4ccc8d2` (run `50043889854`) and `7287dd9a57cfab105a9e4a98fa3a2460b73c22a5` (run `50492914643`); the remediation head `b117bf6` requires a fresh CI run.
- **Security assessment:** AI adversarial review complete (P0 + connector reports); no Critical; one High (workspace binding) fixed.
- **Independent review:** DEFERRED by owner decision (no eligible reviewer) — not passed.
- **Dependency integration:** remediation merged into `release/1.0.0-rc.1` at `b117bf6`.
- **User-journey acceptance:** PARTIAL — operator-reported local sign-in/interaction; full matrix outstanding.
- **Operational acceptance:** pending infrastructure, backup/restore, monitoring, TLS and penetration-test evidence.
- **Release authorisation:** not granted.

## 6. Release discipline

- Keep `main` unchanged until all mandatory gates pass and the final release PR is approved.
- Do not squash dependent integration commits where doing so would obscure the reviewed dependency chain.
- Do not enable live connector credentials or autonomous execution as part of RC acceptance.
- Any change after candidate validation invalidates the relevant evidence and requires the affected gates to be rerun.
- Record the exact final commit SHA, workflow run IDs, review approvals, migration state and residual-risk register before promoting this candidate.

## 7. Local acceptance evidence — 19 December 2026

Local validation was performed from an isolated worktree at application code commit
`7287dd9a57cfab105a9e4a98fa3a2460b73c22a5`, using Compose project
`pentagon-local`. The original remediation workspace and pre-existing PostgreSQL
volumes were left untouched.

| Check | Observed result |
|---|---|
| Docker images | API, migration and web images built successfully |
| PostgreSQL | PostgreSQL 17 initialised; database health check passed |
| Database roles | `pentagon_migrator` and `pentagon_app` created with login enabled |
| Migration | Migration container exited 0; revision `0015_integration_registry` |
| API liveness | HTTP 200 |
| API readiness/database | HTTP 200; database reachable |
| Command-centre health | HTTP 200 |
| Tenant RLS | RLS enabled on users, organisations, workspaces and both membership tables; FORCE RLS enabled on organisations, workspaces and membership tables |
| User acceptance | Operator confirmed successful login using existing saved credentials and reported application interaction was working |

Limitations and follow-up:
- The operator-reported interaction is not a substitute for the full role, denial,
  workspace-switching, approvals and audit-traceability matrix.
- PostgreSQL initialisation logged a trust-authentication warning for local
  connections; inspect effective `pg_hba` rules before production use.
- This evidence is local development acceptance only. No production infrastructure,
  production secrets, live connector credentials or live external agents were used.
- The local PostgreSQL host port is bound to loopback only.

The manifest update itself is documentation-only and requires its own branch CI
confirmation. The application code evidence above remains tied to commit
`7287dd9a57cfab105a9e4a98fa3a2460b73c22a5`.

## 7. Security remediation and regression evidence — 19 December 2026

Adversarial security assessment closed four findings; each is merged into this
candidate with a regression test. Full local regression at the integrated head
`b117bf6`:

| Finding | Severity | Fix |
|---|---|---|
| CONN-01 GitHub workspace binding absent | High | explicit `PENTAGON_GITHUB_WORKSPACE_ID`, enforced on status/PRs/workflow-runs |
| CONN-02 OXCART tenant/org not asserted | Medium | expected tenant/organisation fail-closed |
| AUTH-02 `/auth/reauth` unthrottled | Medium | account-keyed throttle |
| AUTH-04 `audit.read` inversion | Low | member += audit.read |
| P0-DB-04 unused DELETE grant | Low | migration `0016` REVOKE |
| P0-DB-05 credential tables not FORCE RLS | Info | migration `0016` FORCE |

| Check | Result |
|---|---|
| `ruff check .` | pass |
| Backend unit | 125 passed |
| Backend PostgreSQL integration (fresh DB, migrations 0001–0016) | 10 passed |
| Mesa worker | 19 passed |
| Frontend type-check + production build | pass |

Migration head is `0016_security_hardening` (additive, Revises `0015`). No
migration history was rewritten.

**Current verdict:** security remediation integrated and regression green at
`b117bf6`; independent review DEFERRED by owner decision; NOT READY FOR
PRODUCTION and NOT APPROVED FOR RELEASE pending operational acceptance,
penetration testing, a fresh CI run on `b117bf6`, and (when a reviewer is
available) the independent review of PRs #21 and #23.

## 8. Engineering metrics read-only reconciliation — 22 December 2026

The PENT-002 metrics remediation is being reconciled into this release line through draft PR #33, based on release-candidate head `410b330780864949506d2cacb93d8847f423b407`. The separate PR #32 is not merged and remains unchanged.

The reconciliation adds a strictly read-only metrics endpoint, a SELECT-only monthly budget snapshot, SQL-backed duration aggregation, bounded agent/provider/source report groups, explicit success/cancellation denominators and UTC reporting semantics. The dedicated `engineering.metrics.read` permission is workspace-scoped and granted to workspace owners/admins only; organisation ownership does not override a member/viewer workspace role. Tests cover mixed-role endpoint authorization, PostgreSQL tenant filtering, and non-mutation of budget/period records while retaining the existing aggregate regression test.

The release candidate's external TLS reverse-proxy contract is retained. The separate Caddy deployment overlay from PR #32 is deliberately not imported because it would introduce a competing edge topology before the hosting decision is made.

The exact final PR #33 head must pass full CI. This reconciliation does not close the wider user-journey, independent security, staging, backup/restore, monitoring, WAF/rate-limit, penetration-test or production authorization gates. No merge or deployment is authorized by this update.
