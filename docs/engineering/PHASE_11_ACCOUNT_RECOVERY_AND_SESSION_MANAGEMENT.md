# Phase 11 — Account recovery and session management

## MFA recovery codes

- An authenticated user may generate ten one-time recovery codes only after a recent passkey verification.
- Each code uses 128 bits of cryptographic randomness and is shown only in the generation response.
- Only HMAC-SHA256 digests are stored; the clear codes are never persisted.
- Every code is single-use and is consumed under a row lock. Replaying a code is rejected.
- Rotating codes soft-revokes all unused codes from the previous set.
- A user who loses all enrolled passkeys can authenticate with the account password and use a saved recovery code to establish the same five-minute MFA step-up, then register a replacement authenticator.
- Failed recovery-code verification shares the account-keyed login throttle.

The Settings passkey manager lets users generate, copy, hide and consume recovery codes. Codes are held only in browser component memory after issue and are not returned by any later list endpoint.

## Active session and device governance

- The login request records a bounded User-Agent string as descriptive session metadata; it is not treated as a trusted device identity.
- Settings lists the authenticated user's active, unexpired sessions and identifies the current session.
- Users can revoke another active session. Production requires a recent passkey/recovery-code step-up before revoking a different device. Local development requires recent password reauthentication.
- Revocation is per-session; refresh and access tokens for the selected session are rejected by the existing session checks.

## Boundaries

This phase does not implement password reset, email delivery, identity-proofed helpdesk recovery, device fingerprinting or remote IP attribution. Recovery codes require the account password to regain a signed-in session. If the password and all recovery codes are lost, a separately controlled verified support process is still required. User-Agent values are attacker-controlled display metadata, not evidence of device integrity.

## Verification

Unit tests cover single-use code consumption, digest-only persistence, code-set rotation, active-session listing, current-session identification, expiry filtering, per-session revocation and the step-up gate. CI runs the migration chain through revision 0011, backend tests, lint, frontend type-check/build and container health validation.
