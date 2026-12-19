# PENTAGON — P0 Security Review (PR #21: database, identity & RBAC)

**Status:** Adversarial source review (AI) — not an independent human approval.
**Scope:** `release/1.0.0-rc.1` @ `30a5b9a` (P0 hardening = DB roles/RLS, config, identity/permissions).
**Reviewer:** Security-review agents (AI). **Independent human review still required.**

## Summary

The P0 hardening is materially sound. No Critical or High finding is supported.
The D-02 organisation/workspace scope-escalation is genuinely fixed at the
authority-of-record (`permissions_for_scope`); the migrator/runtime role boundary
and RLS coverage are correct; refresh-token rotation, server-side sessions,
WebAuthn/recovery-code step-up and production config fail-closed behaviour are
all present. Findings are defense-in-depth and governance items, the most
material being two Medium items (password-hash exposure to the runtime role, and
an unthrottled post-auth password-verification endpoint).

**Scope caveat:** the DB and identity sub-reviews were performed against the
working tree `e510320` (the PR #21 source) because those agents lacked git/DB
tooling. This report reconciles the key files (`permissions.py`, `config.py`,
`dependencies.py`, `passkeys_router.py`, `migrations/`) against the exact RC SHA
`30a5b9a`; the integration permissions (`integration.github.read`,
`integration.oxcart.read`) exist in the RC and the matrix below reflects the RC.

## Authorization matrix (reconciled to RC)

`A` = allowed · `D` = denied (403) · `U` = unauthenticated (401) · `†` = recent-MFA
step-up required when `require_mfa_for_sensitive_actions` is enabled (forced in
production).

| Action | platform_admin | org owner (ws viewer) | ws owner | ws admin | member | viewer | unauth | revoked | inactive |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| objective.create | A | D | A | A | A | D | U | U | U |
| agent.manage | A | D | A | D | D | D | U | U | U |
| approval.decide | A† | D | A† | A† | D | D | U | U | U |
| policy.manage | A† | D | A† | D | D | D | U | U | U |
| integration.manage | A | D | A | A | D | D | U | U | U |
| integration.github.read | A | D | A | A | D | D | U | U | U |
| integration.oxcart.read | A | D | A | A | D | D | U | U | U |
| organisation.manage | A | A | D | D | D | D | U | U | U |
| audit.read | A | A | A | A | **D** | A | U | U | U |

Notes:
- `integration.github.read` / `integration.oxcart.read` are granted to workspace
  `owner` and `admin` only. This is what makes CONN-01 (missing workspace binding)
  a cross-workspace read path: any tenant's owner/admin holds the provider-read
  permission in the RC.
- `member` lacks `audit.read` while `viewer` has it — AUTH-04 inversion.
- An org `owner` with a workspace `viewer` role is denied all workspace writes
  (D-02 upheld). A workspace `owner` with an org `member` role is denied
  `organisation.manage`.

## Findings — database & RLS

### P0-DB-01 — Medium — `authenticate_user` exposes password_hash to the runtime role
`migrations/versions/0002_users_rls_auth.py` returns `password_hash` from a
SECURITY DEFINER function executable by `pentagon_app`. Not reachable
unauthenticated, but any runtime-role compromise yields every Argon2 hash for
offline cracking. Move verification into the DB, or restrict the function's
return and document the tradeoff; add an integration assertion that `pentagon_app`
cannot `SELECT password_hash` directly.

### P0-DB-02 — Low — `pentagon_migrator` is a full superuser
`FORCE RLS` is therefore moot for the migration role. Run migrations as a
non-superuser schema owner; keep a separate never-network-exposed bootstrap admin.

### P0-DB-03 — Informational — content-table RLS is tenant-scoped, not membership-aware
Policies assert `organisation_id/workspace_id = app.*` but not membership.
Application layer enforces membership first (correct today); consider
membership-aware predicates for high-value tables as defense-in-depth.

### P0-DB-04 — Low — unused `DELETE` grant on `passkey_credentials`
Soft-revoke uses `UPDATE` only; drop the `DELETE` grant.

### P0-DB-05 — Informational — inconsistent `FORCE RLS`
`auth_sessions` (documented), and `passkey_credentials`/`webauthn_challenges`/
`mfa_recovery_codes` (undocumented) are ENABLED-only. Add `FORCE` + comment to the
three credential tables.

### P0-DB-06 — Informational — revision/docstring drift + placeholder alembic URL
Align `0011`/`0012` revision IDs with filenames; strip the placeholder URL from
`alembic.ini`.

### P0-DB-07 — Informational — tenant GUC locality relies on `is_local=true`
Correct today, but add a pool `reset_on_return`/`connect` hook clearing
`app.user_id`/`app.organisation_id`/`app.workspace_id` so correctness never
depends on call-site discipline.

## Findings — identity, authentication & RBAC

### AUTH-01 — Low — login timing oracle / email enumeration
Missing-account path skips Argon2 (fast 401) vs present-account (slow). Run a
dummy Argon2 verify on missing accounts; add per-IP/global rate limit.

### AUTH-02 — Medium — `/auth/reauth` password verification is not throttled
`passkeys_router.reauthenticate` calls `verify_password` without
`reserve_login_attempt`, so a session holder can brute-force the password then
register their own passkey. Route it through the account-keyed throttle.

### AUTH-03 — Low — org role consulted in workspace-scoped cancel authorization
`approval_router`/`runtime.router` cancel paths check
`{organisation_role, workspace_role} ∩ {owner, admin}`, letting an org owner who
is a workspace member cancel others' items. Derive owner/admin authority from
`workspace_role` only.

### AUTH-04 — Low — `audit.read` granted to viewer but not member
Role inversion; add `audit.read` to `member` and update pinned test sets.

### AUTH-05 — Informational — `organisation.manage`/`workspace.manage` granted but unenforced
No endpoint requires them; platform_admin still needs a membership for context.
Document or drop until enforced.

### AUTH-06 — Informational — single secret for JWT + HMAC pepper
`jwt_secret_key` also peppers throttle/recovery digests. Use a dedicated
`hmac_pepper`; refuse to boot on placeholder secret in every environment.

### AUTH-07 — Low — no per-IP login rate limit
Account-keyed only; add a per-IP/network axis.

## Verified controls (sound)

- Migrator/runtime role boundary: `pentagon_app` non-superuser, non-owner, no
  BYPASSRLS, cannot `SET ROLE` to migrator; distinct credentials validated in
  production; per-table minimal grants (one excess in P0-DB-04).
- Three SECURITY DEFINER functions with fixed `search_path`, `REVOKE PUBLIC`,
  narrow `EXECUTE` grants, parameterized.
- Every tenant table has RLS (most FORCED); `users`/`worker_credentials`/`auth_sessions`
  ENABLED-only with trusted-function justification.
- Tenant context set transaction-locally (`is_local=true`) at every site; cannot
  leak across pooled connections.
- Migration chain 0001–0015 linear and valid.
- Password/Argon2, account-keyed HMAC throttle, HS256 JWT with full claim set,
  short-lived, refresh rotation + reuse-detection revocation, server-side
  sessions, passkey/WebAuthn with single-use challenges + recent-MFA step-up,
  one-time HMAC recovery codes, D-02 scope separation, `*` only for explicit
  platform admin.
- Production config fails closed on placeholder secrets, MFA-off, non-HTTPS
  WebAuthn, and non-distinct DB roles.

## Verdict

The P0 hardening is coherent and correct at the authority boundaries; no
Critical/High issue is evidenced. The two Medium items (P0-DB-01, AUTH-02) and
the governance items (AUTH-03, AUTH-04, P0-DB-04) should be remediated before
release, but none is a release-stopping vulnerability by itself.
