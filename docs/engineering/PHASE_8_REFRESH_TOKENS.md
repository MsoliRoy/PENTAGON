# Phase 8 — Refresh-token rotation and session replay detection

## Session lifecycle

- Each successful login issues a short-lived access JWT bound to a server-side authentication session.
- A separate high-entropy opaque refresh token is issued once. The API stores only its SHA-256 digest.
- The session is bounded by a fixed configurable refresh lifetime (1–90 days; default 30 days).
- Every refresh atomically replaces the stored digest and returns a new refresh token plus access JWT.
- Reuse of a prior refresh token revokes the associated session and records the replay timestamp and reason.
- An expired or revoked session cannot be refreshed; an inactive account is also denied.
- Logout revokes the server-side session, invalidating all access tokens associated with it.

## Database security

Migration 0008 adds the refresh digest and reuse-detection timestamp to the RLS-protected auth_sessions table. A narrowly scoped SECURITY DEFINER function performs row-locked token rotation so two requests cannot both rotate the same token successfully. Public function execution is revoked; only pentagon_app is granted execution. The application never stores or logs the plaintext refresh value.

## Browser session

The Next.js login endpoint stores access and refresh tokens in separate HTTP-only, SameSite=Lax cookies. The same-origin workspace API proxy attempts refresh if the access cookie is absent or the API returns 401, retries the original request once, and replaces both cookies. Invalid refresh credentials clear the local authentication cookies; transient identity-service failure returns a temporary error instead of silently discarding the session. Logout clears both cookies and calls the API revocation endpoint.

## Operational caution

Refresh tokens are single-use. Concurrent requests that all encounter an expired access token can race to rotate the same refresh token; only one rotation is valid, and stale replay revokes that session by design. The first deployment should coordinate refresh at the browser/session boundary and keep a single active refresh attempt per session. This behaviour must be stress-tested before horizontal scaling.

## Remaining release gates

WebAuthn passkey registration and MFA step-up are now implemented in Phase 9. Recovery codes, account recovery, session/device management UI, login throttling, API rate limits and independent security testing remain outstanding.
