# PENTAGON 1.0.0 — Independent Review Request & Evidence Package

**Purpose:** package the security evidence so an eligible independent human
reviewer can formally approve PR #21 (P0 hardening) and PR #23 (connectors),
the two mandatory independent-review gates.
**Prepared by:** Release Commander (AI).
**Status:** BLOCKED — no eligible reviewer is currently nominated in the repository.

> Per the release mandate, an AI adversarial assessment is **not** a substitute
> for independent human GitHub approval. This package is reviewer-ready; it does
> not constitute an approval.

## 1. What requires review

| PR | Scope | Review focus |
|---|---|---|
| #21 | P0 security/database hardening | database-role bootstrap, migrator/runtime separation, tenant RBAC, RLS, production configuration, audit |
| #23 | GitHub + OXCART secure connectors | GitHub App credential handling, workspace binding, repository allowlist, provider scopes, OXCART tenant mapping, response bounds, audit |

## 2. Reviewer inputs (all on branch `release/closure-evidence`)

- `PENTAGON_P0_SECURITY_REVIEW.md` — database + identity/RBAC findings and authorization matrix.
- `PENTAGON_CONNECTOR_SECURITY_REVIEW.md` — connector findings (CONN-01 High + remediation).
- `PENTAGON_RELEASE_CLOSURE_TRACKER.md` — findings register, blocker register, gate status.

## 3. Candidate under review

- Integrated candidate: `release/1.0.0-rc.2`
- Base: `release/1.0.0-rc.1` (`30a5b9a`)
- Remediation branches merged in: `release/workspace-isolation-rc` (CONN-01),
  `release/security-remediation-rc` (CONN-02, AUTH-02, AUTH-04, migration `0016`).

## 4. Findings requiring human disposition

| ID | Severity | Disposition requested |
|---|---|---|
| CONN-01 | High | Fixed (workspace binding cherry-picked) — confirm adequacy |
| P0-DB-01 | Medium | RISK-ACCEPTED (Argon2-in-app; no unauth path) — confirm acceptance |
| P0-DB-02 | Low | migrator-superuser — accept or schedule de-superuser |
| AUTH-01, AUTH-03, AUTH-07 | Low | accept or schedule per-IP rate limit / cancel-authz / timing fix |
| CONN-03, CONN-04 | Low | accept or schedule registry-gate hardening / rate-limit handling |

## 5. Test evidence (at `release/1.0.0-rc.2`)

- `ruff check .` — pass.
- Backend unit: **125 passed**.
- Backend PostgreSQL integration: **10 passed** (fresh DB, migrations `0001…0016`).
- Mesa worker: **19 passed**.
- Frontend `tsc --noEmit` + `next build` — pass.

## 6. Outstanding questions for the reviewer

1. Is the CONN-01 remediation (explicit `PENTAGON_GITHUB_WORKSPACE_ID`, enforced on
   status/PRs/workflow-runs) sufficient as the GitHub tenant boundary, or must the
   repository allowlist also become per-workspace?
2. Is the OXCART expected-tenant/organisation assertion (CONN-02) the right
   independent control, or should OXCART issue tenant-bound tokens via a different mechanism?
3. Is the P0-DB-01 risk acceptance (password hash readable by the runtime role via
   the trusted auth function) acceptable for a 1.0 control-plane release, given
   Argon2id and no unauthenticated path?
4. Is migrator-superuser (P0-DB-02) acceptable for this release, or a hard blocker?

## 7. Required action

Nominate a qualified human reviewer (not the repository author) to review PRs #21
and #23 against the reports above and record a formal GitHub review. Release
remains HOLD until this gate is satisfied.
