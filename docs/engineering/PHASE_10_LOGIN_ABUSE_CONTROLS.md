# Phase 10 — Account-keyed login abuse controls

## Delivered

- Login attempts are reserved atomically in the database before password verification, so multiple API instances share one account-level limit.
- Eight attempts in a rolling 15-minute window trigger a 15-minute lockout. Requests during the active lockout receive HTTP 429 and a bounded `Retry-After` header.
- Successful password authentication clears the account's throttle state.
- The throttle key is an HMAC-SHA256 digest of the normalized email, keyed with the server-side signing secret. Raw email addresses, passwords and client IP addresses are not written to the throttle table.
- Expired rows are opportunistically purged on login attempts. The cleanup timestamp is indexed.
- The migration restricts the pre-authentication table to the runtime database role. It is deliberately not tenant-RLS scoped because no authenticated user context exists at login time.
- PostgreSQL and SQLite upsert paths are tested; CI validates the migration and backend integration suite.

## Deliberate limits

This is account-keyed application throttling, not a complete abuse platform. It does not provide source-IP/ASN reputation, device fingerprinting, bot challenges, global endpoint budgets, adaptive risk scoring or API-wide rate limiting. Those controls belong at the trusted ingress/WAF layer and in a separately governed abuse-monitoring service. The application does not trust arbitrary `X-Forwarded-For` headers.

Account lockout creates an availability trade-off: an attacker can intentionally trigger the lock for a targeted account. The 15-minute cap bounds this exposure; production deployments should add trusted edge controls and verified account recovery before relying on this mechanism as the sole authentication-abuse defence.

## Verification

Unit tests cover the threshold, lockout persistence, reset after the lockout window, keyed digest storage and reset after a successful login. The normal CI pipeline additionally validates migrations, backend integration tests, linting, frontend build and container health.
