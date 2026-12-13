# PENTAGON — Phase 1 Integration Registry

## Delivery boundary

Phase 1 delivered a workspace-scoped catalogue and planning registry. Subsequent increments implement a narrow GitHub App read adapter and a one-workspace OXCART read-only adapter on separate draft branches. Neither has provisioned credentials or verified live access. The remaining catalogue entries are planning records.

A registered item means only that the workspace has included that system in its integration plan. It does not mean that credentials exist, a service is reachable, data has been retrieved, or an integration has passed acceptance.

The API exposes the fixed group-system catalogue and permits an authorised workspace owner to record a planned integration. The record contains only the system key, planning status and tenant/audit metadata. It contains no endpoint URL, access token, API key, model prompt, client data or secret reference.

## Security controls

- Every read is scoped to the active organisation and workspace.
- Catalogue visibility requires integration.read; planning registration requires integration.manage.
- PostgreSQL RLS is enabled and forced for the registry table. Runtime access is limited to SELECT and INSERT.
- The database uniqueness constraint prevents duplicate registrations for the same system in one workspace.
- Every registration emits an audit event containing the system key, read-only target mode and planned status.
- Creating or listing a planning record makes no outbound request. The separate GitHub adapter performs only explicitly requested, allowlisted pull-request and workflow metadata reads. The OXCART adapter retrieves only the bounded operational evidence contract and is pinned to one configured PENTAGON workspace. Both require provisioned credentials and successful staging acceptance; neither adds write methods or autonomous tool grants.
- The desired mode is read_only; changing this registry to write-capable operation requires a separate design, authority model and approval path.

## Initial connection gates

| System | Initial gate |
|---|---|
| OXCART | Provider-side tenant-bound service identity and PENTAGON-side one-workspace read adapter are implemented on draft branches. Merge in dependency order, provision the one-time client secret and complete tenant/RLS staging acceptance before live access. |
| GitHub | Read-only App adapter is implemented. Provision the PENTAGON-specific GitHub App, install it only on approved repositories, inject the private key server-side, confirm the repository allowlist and complete staging/security acceptance before the connection is verified. |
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

## Follow-on GitHub implementation

See [GitHub App read-only connector](GITHUB_APP_READ_ONLY_CONNECTOR.md) for the implemented API, token scope, output minimisation, audit behaviour and activation requirements. The GitHub credential status endpoint reports configuration only; a successful repository read is still required to verify a live connection.

## OXCART client implementation

See [PENTAGON OXCART client](PENTAGON_OXCART_CLIENT.md) for the exact three read scopes, one-workspace binding, secret handling, operational evidence schema and activation checklist. The PENTAGON status endpoint reports configuration only; a successful evidence retrieval is required to verify live connectivity.
