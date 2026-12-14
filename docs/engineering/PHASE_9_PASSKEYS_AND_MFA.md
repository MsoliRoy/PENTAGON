# Phase 9 — Passkeys and MFA Step-Up

## Scope

Phase 9 adds server-verified WebAuthn passkey enrollment and authentication, a browser-facing manager in Settings, and a short-lived MFA step-up state bound to the current server-side login session.

The implementation uses the server-side WebAuthn library for ceremony generation and cryptographic verification. The browser transports the WebAuthn credential response to the identity API; it does not establish authentication by itself.

## API surface

The FastAPI routes are mounted under /api/v1:

- POST /auth/reauth — confirms the account password and records a recent password-verification timestamp on the current session.
- GET /auth/passkeys — lists the account's active passkeys.
- POST /auth/passkeys/registration/options and /registration/verify — starts and verifies passkey registration.
- POST /auth/passkeys/authentication/options and /authentication/verify — starts and verifies passkey authentication, then records MFA step-up on the current session.
- DELETE /auth/passkeys/{credential_id} — revokes a credential after recent passkey verification.

The Settings page provides the browser flow through a same-origin identity proxy. The proxy attaches access tokens server-side and participates in the existing HTTP-only refresh-token rotation flow.

## Challenge and credential controls

- Challenges use 32 bytes of server-generated randomness, expire after five minutes and are bound to the authenticated user, active session and ceremony type.
- A challenge is consumed once before credential verification; a replay or expired challenge is rejected.
- Registration requires password confirmation within the previous five minutes.
- Registration and authentication verify the expected RP ID and exact configured origin and require authenticator user verification.
- The database stores the credential ID, public key, sign counter, transports, device type, backup state, display name and timestamps. PENTAGON does not persist authenticator private keys.
- Authentication updates the stored sign counter and last-used timestamp.
- Passkey removal requires a recent MFA verification. When sensitive-action MFA is enabled, the last active passkey cannot be removed.

## Sensitive-action step-up

When REQUIRE_MFA_FOR_SENSITIVE_ACTIONS=true, the permission dependency requires a passkey verification recorded within the preceding five minutes for:

- approval.decide
- policy.manage
- agent.run.worker_manage

The MFA timestamp is stored on the active server-side authentication session, not in a client-provided header or request body. Revoking or expiring the session removes its ability to satisfy the step-up check.

## Production configuration

The API receives these settings through Compose:

- WEBAUTHN_RP_ID — production relying-party domain.
- WEBAUTHN_RP_NAME — relying-party display name.
- WEBAUTHN_ORIGIN — exact HTTPS origin of the deployed command centre.
- REQUIRE_MFA_FOR_SENSITIVE_ACTIONS=true — mandatory in production.

Production startup verifies that the configured origin uses HTTPS and is the RP ID or a subdomain of it; it also rejects disabled sensitive-action MFA enforcement. Local development defaults remain localhost and http://localhost:3000.

## Verification

CI covers the settings invariants, password reauthentication, passkey listing, session-bound registration challenge creation, rejection of invalid registration evidence and one-use challenge replay. The broader CI pipeline validates migrations through 0009_passkeys_and_mfa, lint, backend integration tests, frontend production build, container images and default Compose health.

CI does not provide a physical authenticator or emulate a complete successful browser/hardware ceremony. Before production acceptance, perform supported-browser/platform-authenticator tests over the exact deployed HTTPS origin and independently review the WebAuthn relying-party configuration.

## Remaining release gates

- Account recovery and recovery after loss of all registered passkeys.
- Device lifecycle/support processes and rate limiting/abuse protection.
- Independent WebAuthn/MFA security review and penetration testing.
- Remaining PENTAGON release gates: hostile-code OCI/VM isolation, destination-level egress controls, cost/token budgets, operational monitoring, backup restoration and incident response.

PENTAGON remains not production-ready.
