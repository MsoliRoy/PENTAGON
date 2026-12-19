# PENTAGON — Release Closure Tracker

**Status:** HOLD — production release not authorised.
**Release candidate:** `release/1.0.0-rc.1`
**Owner:** Release Commander (AI) — human release authority required for any promotion.
**Last updated:** 19 December 2026

This is the persistent evidence register for the v1.0.0 release-closure and
security-assurance programme. No gate is marked passed without evidence. AI
security reviews are adversarial assessments, **not** a substitute for independent
human review.

---

## 1. Repository truth (verified)

| Ref | SHA |
|---|---|
| `main` | `57bd533996ad03aff6cda30d23cdbdcb8efdb862` (frozen) |
| `release/1.0.0-rc.1` head | `30a5b9ad96e4d47801c0947d2b542fcb84f12832` |
| `integration/secure-connectors-2026` head | `995a760259d51b246f2153928b98c4dba2e04477` |
| RC↔connector merge base | `265c337150655243a3008b8f563799637142aa6c` |

## 2. Dependency graph (verified ancestry)

```
main (57bd533)
 └─ PR #16  integration/coherent-platform-2026        (draft — integration programme; records the regression hazard)
     └─ PR #21  integration/p0-hardening-reconciled-2026  (P0 hardening, head 4043843)
         └─ PR #23  integration/secure-connectors-2026    (GitHub/OXCART connectors, head 995a760)
             ├─ PR #24  integration/executive-desk-2026   (My Desk, head dec60f3)
             └─ PR #29  workspace isolation → release/1.0.0-rc.1  (draft)
                 └─ release/1.0.0-rc.1 (head 30a5b9a)
                     └─ PR #27  universal orchestration docs (draft)
```

### Known gap (material)
The RC (`30a5b9a`) descends from connector base `265c337` but is **missing the 9
workspace-isolation commits** (`a77d744`…`995a760`) that enforce
`PENTAGON_GITHUB_WORKSPACE_ID` on the GitHub connector. PR #29 carries them. Until
integrated, the RC's "workspace-bound connector" description is not backed by code.

## 3. PR disposition

| PR | Scope | Head | State | Decision |
|---|---|---|---|---|
| #16 | coherent-platform programme | `5373604` | draft | documentation baseline; not a runtime merge |
| #21 | P0 hardening | `4043843` | open | REQUIRES independent review |
| #22 | ecosystem architecture docs | — | open | verify compatibility only |
| #23 | secure connectors | `995a760` | open | REQUIRES independent connector review |
| #24 | Executive Desk | `dec60f3` | open | validate stacked dependency |
| #25 | RC assembly | `30a5b9a` | draft | HOLD |
| #27 | universal orchestration docs | `a167731` | draft | scope/assessment only |
| #28 | superseded Compose-only fix | `e752223` | **closed unmerged** | do NOT resurrect |
| #29 | GitHub workspace isolation | `995a760` | draft | integrate after review + CI |

## 4. Release blocker register

| ID | Blocker | Severity | Owner | Status |
|---|---|---|---|---|
| B-01 | Independent review of PR #21 (P0/database) | Critical | human reviewer | OPEN |
| B-02 | Independent review of PR #23 (connectors) | Critical | human reviewer | OPEN |
| B-03 | PR #21–#24 not formally integrated | High | release eng | OPEN |
| B-04 | PR #29 workspace-isolation missing from RC | High | release eng | OPEN (PR drafted) |
| B-05 | User-journey acceptance | High | QA | OPEN |
| B-06 | Operational readiness (TLS/secrets/backups/monitoring/rate-limit) | High | ops | OPEN |
| B-07 | Worker isolation + penetration test | Critical | security | OPEN |
| B-08 | Operator permission-precedence tests | Medium | ops | OPEN |
| B-09 | Release manifest reconciled to final SHA | Medium | release eng | PARTIAL (30a5b9a is docs) |

## 5. Findings register

Findings from the three specialist security reviews are recorded below as they
complete. A finding blocks release while `Critical`/`High` and open.

| ID | Severity | Component | Status | Evidence |
|---|---|---|---|---|
| CONN-01 | High | GitHub connector workspace binding absent from RC | **FIXED** | `release/workspace-isolation-rc` (cherry-pick `a77d744…995a760`) + `test_github_workspace_binding.py` |
| CONN-02 | Medium | OXCART tenant/org not independently asserted | **FIXED** | `release/security-remediation-rc` `4cc94f5` (expected tenant/org fail-closed) |
| CONN-03 | Low | registry "active boundary" is decorative | OPEN | see review |
| CONN-04 | Low | GitHub client no rate-limit/Retry-After | OPEN | see review |
| CONN-05 | Info | provider-read audit uses random resource_id | OPEN | see review |
| P0-DB-01 | Medium | `authenticate_user` returns password_hash to pentagon_app | RISK-ACCEPTED | Argon2id; runtime role already app's trusted DB role; no unauthenticated path; revisit if in-DB Argon2 available |
| P0-DB-02 | Low | `pentagon_migrator` is superuser (FORCE RLS moot) | OPEN | de-superuser migrator (ops/migration change) |
| P0-DB-03 | Info | RLS tenant-scoped but not membership-aware on content tables | OPEN | membership-aware policies |
| P0-DB-04 | Low | unused DELETE grant on passkey_credentials | **FIXED** | migration `0016` (REVOKE DELETE) |
| P0-DB-05 | Info | 3 credential tables ENABLED-only (no FORCE) | **FIXED** | migration `0016` (FORCE RLS) |
| P0-DB-06 | Info | revision/docstring drift + placeholder alembic URL | OPEN | align IDs, strip URL |
| P0-DB-07 | Info | tenant GUC locality depends on is_local=true | OPEN | pool reset hook |
| AUTH-01 | Low | login timing oracle / email enumeration | OPEN | dummy Argon2 + per-IP limit |
| AUTH-02 | Medium | `/auth/reauth` password check unthrottled | **FIXED** | `release/security-remediation-rc` `4cc94f5` (account-keyed throttle) |
| AUTH-03 | Low | org role consulted in workspace cancel authz | OPEN | derive from workspace_role |
| AUTH-04 | Low | `audit.read` on viewer not member (inversion) | **FIXED** | `release/security-remediation-rc` `4cc94f5` (member += audit.read) |
| AUTH-05 | Info | `organisation.manage`/`workspace.manage` unenforced | OPEN | implement or drop |
| AUTH-06 | Info | JWT key doubles as HMAC pepper | OPEN | dedicated hmac_pepper |
| AUTH-07 | Low | no per-IP login rate limit | OPEN | add per-IP axis |

## 5a. Remediation branches

| Branch | Fixes | Base | Tests |
|---|---|---|---|
| `release/workspace-isolation-rc` | CONN-01 | `release/1.0.0-rc.1` | ruff + 120 unit |
| `release/security-remediation-rc` | CONN-02, AUTH-02, AUTH-04 | `release/1.0.0-rc.1` | ruff + 123 unit |

> Note: the database review was performed against the working-tree `e510320` (the PR #21 source) because its environment had no git/DB tooling; the exact `30a5b9a` RC delta is unverified by that agent and must be re-checked at the final SHA.

## 6. Release gates

| Gate | Status | Evidence |
|---|---|---|
| Repository consistency | VERIFIED | section 1–2 above |
| PR dependency integration | MERGED (rc.1 = b117bf6) | workspace-isolation + security-remediation merged into release/1.0.0-rc.1 |
| Database & RLS security | REVIEWED (AI) | no Critical/High; migration `0016` fixes P0-DB-04/05 |
| Identity & authentication | REVIEWED (AI) | AUTH-02 fixed |
| Connector security | REVIEWED (AI) | CONN-01 High fixed |
| Workspace isolation | FIXED (integrated) | `release/1.0.0-rc.2` |
| Backend regression | PASSED (rc.2) | 125 unit + 10 Postgres integration + 19 Mesa |
| Frontend regression | PASSED (rc.2) | typecheck + production build |
| CI/CD | PARTIAL | candidate CI `50043889854` stale; needs rc.2 CI |
| Docker & migration acceptance | PARTIAL | migration 0001–0016 clean on fresh PG; image build pending |
| User-journey matrix | PENDING | |
| TLS & secrets | NOT STARTED | operational, founder-gated |
| Monitoring & incident response | NOT STARTED | operational |
| Backup & restore | NOT STARTED | operational |
| Penetration testing | NOT STARTED | external |
| Worker isolation | NOT STARTED | external assessment |
| Release manifest | PARTIAL | |
| Human release authorisation | NOT GRANTED | |

## 7. Release verdict

**HOLD.** The security remediation is integrated (`release/1.0.0-rc.1` head
`b117bf6`) and the full local regression is green. The independent human review of
PRs #21/#23 is **DEFERRED by owner decision** (no eligible reviewer; not passed),
and release remains blocked on operational acceptance, penetration testing, and a
fresh CI run on the integrated head. `main` is unchanged.
