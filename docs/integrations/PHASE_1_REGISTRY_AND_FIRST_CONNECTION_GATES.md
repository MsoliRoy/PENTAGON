# PENTAGON — Phase 1 Integration Registry

## Delivery boundary

Phase 1 delivers a workspace-scoped catalogue and planning registry. It does not establish a live network connection.

A registered item means only that the workspace has included that system in its integration plan. It does not mean that credentials exist, a service is reachable, data has been retrieved, or an integration has passed acceptance.

The API exposes the fixed group-system catalogue and permits an authorised workspace owner to record a planned integration. The record contains only the system key, planning status and tenant/audit metadata. It contains no endpoint URL, access token, API key, model prompt, client data or secret reference.

## Security controls

- Every read is scoped to the active organisation and workspace.
- Catalogue visibility requires integration.read; planning registration requires integration.manage.
- PostgreSQL RLS is enabled and forced for the registry table. Runtime access is limited to SELECT and INSERT.
- The database uniqueness constraint prevents duplicate registrations for the same system in one workspace.
- Every registration emits an audit event containing the system key, read-only target mode and planned status.
- No health probe, outbound HTTP request, model call, write operation or autonomous tool grant is implemented by this increment.
- The desired mode is read_only; changing this registry to write-capable operation requires a separate design, authority model and approval path.

## Initial connection gates

| System | Initial gate |
|---|---|
| OXCART | Provision a dedicated read-only service identity and publish a versioned machine-to-machine contract. Existing human-session routes are not sufficient. |
| GitHub | Provision a PENTAGON-specific GitHub App identity with an explicit repository allowlist and read-only permissions. |
| Roy AI | Qualify a model for the required capability, enable a PENTAGON-specific capability allowlist and verify application policy. The current legacy model route is not approved for strict reasoning. |
| EVA | Reconcile the canonical runtime/API and prove household- and legal-entity-level authorisation before requesting data. |
| ORBIT | Provision distinct OIDC service identities and grants; consume only validated and provenance-backed source states. |
| HANAWI | Approve child-data purpose, lawful basis, consent and retention controls before any integration. |
| Hedge Fund / Trading | Keep segregated; require investment, pre-trade and simulation/live controls. |
| USSD | Approve subscriber-data purpose, minimisation and retention boundaries. |
| Cloud | Use an infrastructure-specific identity; never expose infrastructure secrets to PENTAGON. |

## Exit criteria for a live read-only connector

A future connector must not be marked verified until it has:

1. An owning source-system team and a versioned OpenAPI or event contract.
2. A distinct, short-lived service identity with explicit audience, tenant/workspace mapping and least-privilege scopes.
3. A documented purpose, data classification, source-of-truth owner, retention period and approved minimum dataset.
4. Server-side secret delivery and rotation; no credentials in browser code, repository files, audit payloads or model prompts.
5. Source-side authorisation and PENTAGON-side permission checks, with cross-tenant negative tests.
6. Bounded timeouts, retries, rate limits, circuit breaking and safe handling of stale or unavailable sources.
7. Provenance and freshness on every imported fact, plus correlation IDs and auditable access.
8. Integration tests against staging and an explicit security review before production enablement.

The registry is a control-plane foundation only. These exit criteria remain mandatory.


## Implementation status — 17 December 2026

The metadata-only registry, workspace scoping and audit foundation are included in PENTAGON integration PR #21. Its CI is in progress and independent security/database review remains required before merge. This does not alter the live-connector exit criteria above.

The GitHub App and OXCART read-only clients have passed their source-branch CI, but have not yet been ported onto the authoritative P0 registry/migration sequence. No live credentials are provisioned by this documentation change. Keep both integrations in planned/configured state until the connector increment is merged, source-side scopes are verified and a staging read is audited.
