# Production Configuration and Deployment Gate

## Fail-closed configuration

The base Compose file remains convenient for local development, but ENVIRONMENT is now configurable. Setting ENVIRONMENT=production activates startup validation in both the API and migration process.

Production refuses to start when any of the following is true:

- The JWT signing secret is a placeholder, shorter than 32 characters, or marked as a local default.
- The API database URL does not use PostgreSQL, the pentagon_app role, a unique non-placeholder password, or a non-loopback host.
- Migrations do not use MIGRATION_DATABASE_URL with the distinct pentagon_migrator role and a separate unique password.
- The access token lifetime exceeds 30 minutes.
- WebAuthn does not use an HTTPS origin whose hostname is the configured relying-party ID or one of its subdomains.
- Sensitive governance actions are not configured to require recent MFA.

The application runtime and migration credentials must remain separate. Never reuse the migration credential in the API container.

## Host secret preparation

Use an approved secret manager or protected deployment environment to provide the following values to Compose. Do not commit a real .env file.

- ENVIRONMENT=production
- PENTAGON_DB_PASSWORD: unique migration-role password, at least 32 characters.
- PENTAGON_APP_DB_PASSWORD: a different unique runtime-role password, at least 32 characters.
- JWT_SECRET_KEY: independent random signing secret, at least 32 characters.
- JWT_ISSUER=pentagon
- JWT_AUDIENCE=pentagon-api
- ACCESS_TOKEN_MINUTES=20
- WEBAUTHN_RP_ID: the production domain (for example, `pentagon.example.com`).
- WEBAUTHN_RP_NAME=PENTAGON
- WEBAUTHN_ORIGIN: the exact HTTPS command-centre origin (for example, `https://pentagon.example.com`).
- REQUIRE_MFA_FOR_SENSITIVE_ACTIONS=true

For a single-host deployment using a protected local env file, restrict it to the deployment account with chmod 600. Generate independent random values using an operating-system cryptographic random generator. Use URL-safe hexadecimal values for database passwords to avoid connection-string escaping ambiguity.

## Start and verify

From the repository root, after setting the environment values:

~~~bash
docker compose config --quiet
docker compose up --build -d
docker compose ps
curl --fail http://127.0.0.1:8000/health/ready
curl --fail http://127.0.0.1:3000/api/health
~~~

The API and web services bind to loopback. Put a TLS-terminating reverse proxy in front of the command centre and keep the API private to the host/application network. Do not expose PostgreSQL or the FastAPI port directly to the public internet.

The database volume must be included in an encrypted, off-host backup regime. This application repository does not provision a cloud secret manager, TLS certificate lifecycle, backup target or monitoring account; those are deployment dependencies and must be configured before real client data is loaded.

## Advisory worker

The worker remains opt-in and has no external side-effect tools. Each approved model operation runs in a fresh, resource-limited child process with no inherited worker credential or control-plane API URL. The parent worker remains a long-lived supervisor and is attached to the internal worker network; the child shares that container's network namespace. This is process-level containment for the fixed advisory provider, not an OCI/VM-grade hostile-code sandbox.

Only enable the worker profile after creating a workspace-scoped worker credential, placing it in a protected secret source, and verifying that the configured Ollama endpoint is private and reachable from the worker container. The current deployment still requires enforceable destination-level egress controls before any broader tool or code execution is introduced.

## Passkeys and sensitive-action step-up

The identity API exposes server-verified passkey registration and authentication. The browser-facing Settings manager performs the ceremonies through a same-origin server-side proxy. Registration requires recent password reauthentication; challenges are user/session-bound, short-lived and one-use. Successful passkey verification records a five-minute MFA step-up on the active server-side session.

In production, set WEBAUTHN_RP_ID to the deployed relying-party domain, WEBAUTHN_ORIGIN to the exact HTTPS command-centre origin under that RP ID, and REQUIRE_MFA_FOR_SENSITIVE_ACTIONS=true. Production startup rejects an insecure/mismatched origin and refuses to start with sensitive-action MFA enforcement disabled. Keep account recovery and lost-all-passkey recovery in the deployment acceptance plan.

## Recovery codes and session management

The account Settings area supports one-time MFA recovery codes and active-session management. Ten high-entropy codes are generated only after recent passkey verification; only keyed digests are stored and each code can be consumed once to establish a five-minute MFA step-up. Rotating a set revokes every unused code from the previous set. A user can sign in with the account password and use a saved recovery code to recover MFA after losing registered authenticators. The session manager lists active sessions with their recorded browser user-agent and permits per-session revocation; revoking another device requires recent MFA in production. This does not reset a forgotten account password or replace an identity-verified support process when both password and all recovery codes are lost. Recovery-code generation and consumption are exposed in the Settings UI; codes are displayed only on issuance.

## Login abuse controls

The identity API atomically reserves account-keyed login attempts in PostgreSQL (and SQLite for local tests). Eight attempts in a rolling 15-minute window trigger a 15-minute lockout; the attempt key is an HMAC digest derived from the normalized email and the server signing secret. Successful login resets the counter. No raw email address, IP address or password is stored in this throttle table. The table is pre-authentication state and is deliberately not tenant-RLS scoped; the migration restricts its privileges to the runtime database role. The browser login proxy forwards a bounded User-Agent for descriptive session metadata and preserves HTTP 429/Retry-After. These application controls do not replace edge/WAF, source-IP/ASN controls, MFA risk signals or rate limiting on other APIs.

## Workspace token budgets

Every workspace receives a monthly token-unit ceiling (default 1,000,000; configure with PENTAGON_DEFAULT_MONTHLY_TOKEN_BUDGET). Run admission reserves an allowance for each retry before creating the approval request. The per-attempt allowance is based on canonical input UTF-8 byte length, a fixed 2,048-unit prompt overhead and the configured maximum output tokens. PENTAGON_MAX_OUTPUT_TOKENS is shared between API reservation calculations and worker output configuration. Reservations persist through retryable failures, release when cancelled before the first attempt, and settle on success, terminal failure or in-run cancellation. Budget and reservation records are tenant-RLS protected. Owners can inspect/change the limit in Run Operations; lowering the ceiling below consumed plus reserved units is rejected.

This is a conservative token-unit quota, not provider-specific tokenization, a USD spend cap or invoice-grade accounting. Actual consumption is worker-reported. Monetary controls require a governed provider/model price schedule and provider invoice reconciliation; the Ollama-only worker has no external pricing registry.

## Release disposition

This change closes the unsafe development-environment override and adds production configuration validation. Per-run process containment is now implemented for the fixed advisory operation. Production is still blocked on password-reset and verified support recovery if both passwords and recovery codes are lost; OCI/VM-grade isolation for future untrusted code/tool workloads; destination-level egress allowlisting; API-wide and source-network rate limiting beyond account-keyed login throttling; provider USD pricing, invoice reconciliation and provider failover; backup recovery testing; monitoring/alerting; live browser/device WebAuthn acceptance; penetration testing; and independent production acceptance. PENTAGON remains **not production-ready**.
