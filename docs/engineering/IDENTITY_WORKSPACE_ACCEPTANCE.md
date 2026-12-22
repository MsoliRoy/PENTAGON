# Identity and Workspace Acceptance — Release Candidate

## Scope

This acceptance increment is stacked on the PENT-002 release-candidate reconciliation branch. It does not merge or alter the release branch. The tests use a migrated PostgreSQL database, the restricted `pentagon_app` application role for HTTP requests, and a migration/admin connection only for isolated fixture setup and teardown.

## Automated journeys

| Journey | Evidence | Acceptance condition |
|---|---|---|
| Invalid sign-in | `test_postgres_refresh_reuse_and_logout_revoke_live_sessions` | Invalid credentials return 401; valid credentials create a usable session |
| Refresh rotation | Same test | Refresh token changes after rotation; the new token and access token work |
| Refresh-token replay | Same test | Reusing the previous refresh token returns 401 and revokes the whole session |
| Logout | Same test | Logout revokes the session; access and refresh credentials stop working immediately |
| Passkey discovery | `test_postgres_passkey_registration_challenges_are_session_bound_and_one_time` | Passkey list is empty for a new account and registration options are issued after login reauthentication |
| WebAuthn challenge binding | Same test | A challenge from one session cannot be consumed by another session belonging to the same user |
| WebAuthn challenge replay | Same test | A consumed registration challenge cannot be reused |
| Workspace discovery | `test_postgres_workspace_switching_stops_immediately_after_membership_revocation` | Only active organisation and workspace memberships are discoverable |
| Workspace switching | Same test | The same live session can resolve two separately authorised workspaces |
| Membership revocation | Same test | Revoking one workspace membership immediately denies context and engineering metrics for that workspace without expiring the session; another valid workspace remains accessible |

## Validation requirements

- Run the complete backend suite against PostgreSQL migrations with the restricted application role.
- Run the frontend type-check and production build.
- Run Mesa worker tests, Compose validation, API/web image builds and isolated-stack readiness checks.
- Record the exact commit SHA and workflow run before treating this increment as CI-accepted.

## Explicitly not certified by these automated tests

- A real browser/device WebAuthn ceremony using a hardware or platform authenticator.
- Device migration, authenticator loss and recovery in a real browser.
- Production IdP, domain, TLS, DNS, secret-manager or customer account configuration.
- Independent security review or penetration testing.
- Backup/restore, monitoring/alerting, WAF, source-network controls or rate limiting at the hosting edge.

These remain separate staging and production release gates. No production credentials or customer data are used by this test increment.
