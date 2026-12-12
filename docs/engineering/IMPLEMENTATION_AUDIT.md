# PENTAGON — Implementation Audit

**Audit date:** 12 December 2026  
**Repository:** https://github.com/MsoliRoy/PENTAGON  
**Implementation branch:** feat/phase-1-foundation  
**Pull request:** #1 — implementation foundation

## 1. Initial repository state

The repository was empty when the implementation began: no application source, migrations, frontend, tests or CI configuration existed. There was no legacy implementation to preserve. The approved architecture and implementation are isolated on the feature branch; the pull request remains a draft.

## 2. Delivered foundation

### Identity and tenant security

- FastAPI and asynchronous SQLAlchemy/PostgreSQL.
- Users, organisations, workspaces and membership model.
- Argon2 password hashing, signed access JWTs, rotating refresh tokens and controlled first-owner provisioning.
- Per-login server-side session records; API requests require an active, unexpired session and logout revokes that login.
- Refresh-token rotation with digest-only storage and replay-triggered revocation of the affected session.
- Membership-based workspace context, role permissions and PostgreSQL RLS.
- Server-verified WebAuthn passkey registration and authentication, using one-use, short-lived challenges bound to the user and active session.
- WebAuthn verifies the configured RP ID and origin and requires authenticator user verification. Only credential IDs, public keys and associated metadata are persisted; authenticator private keys are never stored by PENTAGON.
- Password reauthentication gates passkey registration. A successful passkey ceremony records a five-minute per-session MFA step-up used for sensitive governance and worker-management permissions.
- Settings UI supports passkey enrollment, verification and removal; passkey credential removal requires recent verification and production MFA policy prevents removal of the only active credential.
- One-time MFA recovery codes: ten 128-bit random codes, HMAC-only persistence, one-use consumption and rotation. A saved code restores MFA step-up after passkey loss, provided the user can still authenticate with their password.
- Active session/device review and per-session revocation in Settings. Revoking another session requires recent MFA in production; recorded User-Agent is display metadata, not a trusted device identity.
- Account-keyed login abuse throttling: eight attempts per rolling 15 minutes trigger a 15-minute lockout, using atomic database state and HMAC-only identifier hashes. The web login proxy preserves HTTP 429 and Retry-After.
- Production startup requires an HTTPS WebAuthn origin bound to the configured RP ID and requires MFA enforcement for sensitive actions.

### Command centre and work management

- Next.js authenticated shell with HTTP-only access and refresh cookies and server-side identity/API proxies.
- Organisation/workspace selector, overview, objectives, agent workforce, approvals, activity, integrations and settings.
- Workspace-scoped objective/task lifecycle and advisory-only agent registry.
- Passkey and recovery-code manager embedded in Settings, plus active session/device review and revocation.
- Append-only audit events.

### Governance and execution

- Fail-closed policy rules and payload-digest-bound human approvals.
- Distinct approver quorum, bounded expiry and requester self-approval protection.
- Idempotent run admission; workspace-scoped worker credentials; lease, heartbeat, retry, cancellation and event history.
- Monthly workspace token ceilings with per-run reservations across retries, idempotent settlement and release of unstarted runs; budget state is tenant-RLS protected.
- Optional Ollama advisory worker, strict structured output, redaction and bounded telemetry.
- Per-run disposable process execution with sanitized child environment, control-plane credential separation, Linux CPU/address-space/process/file limits, no-new-privileges, bounded output and process-group cleanup on cancellation.
- Worker has no shell, browser, arbitrary tool execution, secret handoff or external side-effect capability.

## 3. Verification

CI run #288 completed successfully on commit 14d6b4b89b940e48a927a5d0e0223d974c65e0f5 (PR workflow: https://github.com/MsoliRoy/PENTAGON/actions/runs/48969899972). It validated PostgreSQL migrations through the Phase 11 recovery/session migration, Ruff, backend unit and PostgreSQL integration tests, frontend TypeScript and production build, API and command-centre image builds, isolated Compose startup, API readiness and web health. The matching push workflow #287 also passed.

The backend tests additionally cover account login throttling and its reset, HMAC-only account identifiers, recovery-code one-use consumption and rotation, active-session listing, and the step-up gate for revoking another device. The passkey tests cover reauthentication, challenge creation, invalid registration evidence and replay rejection. The disposable child tests cover resource limits, no_new_privs, credential/API-URL separation, temporary-directory cleanup, output caps, cancellation and a production child-to-mock-Ollama request. CI does not emulate a physical authenticator or perform a successful browser/hardware ceremony; that remains a deployment acceptance test.

## 4. Production hardening added

- Compose passes the runtime environment, JWT/session settings and WebAuthn RP/origin/MFA settings into the API container.
- Production API startup rejects weak/placeholder JWT secrets and database URLs that do not use the dedicated pentagon_app role with a strong non-loopback credential.
- Production migration startup requires a separate pentagon_migrator credential and distinct password.
- Production access-token expiry is capped at 30 minutes.
- Migrations 0007–0012 add the RLS-protected session registry, one-time refresh-token rotation/replay state, passkey credentials and session-bound WebAuthn challenges, HMAC-only login throttle state, recovery codes/session device metadata, and workspace monthly token budgets/reservations.
- WebAuthn challenge records are session- and user-bound, short-lived and one-use. MFA step-up is bounded to five minutes and is enforced for approval decisions, policy changes and worker credential management when enabled.
- The advisory worker remains opt-in. Each fixed advisory operation runs in a fresh process with a sanitized environment, OS resource ceilings and process-tree cleanup.

## 5. Remaining production gates

- Password-reset and identity-verified support recovery when both the account password and all recovery codes are lost; formal credential lifecycle and support controls.
- API-wide and source-network rate limiting, bot/credential-stuffing defence beyond account-keyed login throttling, and broader security monitoring.
- OCI/VM-grade isolation for any future untrusted code or arbitrary tool execution. The current per-run process boundary is for the fixed advisory provider only.
- Enforceable destination-level network egress allowlisting.
- Provider-specific USD pricing, invoice-grade reconciliation and provider routing/failover. Phase 12 provides a token-unit quota, not a monetary budget.
- Managed secrets, TLS certificate lifecycle, monitoring, alerting, encrypted backups, tested recovery, incident response and deployment controls.
- Live advisory-worker validation on its target host, including a trusted private Ollama endpoint and production secret delivery.
- Independent threat modelling, security review, penetration testing and formal production acceptance.

## 6. Release disposition

**Not production-ready.** PENTAGON now has per-session revocation, refresh-token rotation/reuse detection, server-verified passkey registration/authentication and a five-minute MFA step-up, account-keyed login throttling with HMAC-only identifier storage, one-time MFA recovery codes, authenticated device-session listing/revocation, and disposable process containment for the fixed advisory operation. The process boundary is not an OCI/VM hostile-code sandbox and does not provide destination-level egress enforcement. Do not run untrusted code or enable arbitrary tool execution. Account recovery, operational controls and independent security acceptance remain release gates. The implementation PR remains a draft; do not load sensitive client data until formal production acceptance.
