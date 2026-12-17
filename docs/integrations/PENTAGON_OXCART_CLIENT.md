# PENTAGON — OXCART read-only service client

## Status

**PENTAGON client implementation:** committed on `integration/oxcart-readonly-client`  
**OXCART provider API:** implemented in OXCART PR #63, stacked on its Stage 3 tenant/RLS branch  
**Credentials:** not provisioned  
**Live connection:** not verified  
**Access mode:** read-only, one PENTAGON workspace to one OXCART service client

## Trust boundary

PENTAGON does not reuse a human OXCART login, a user bearer token, a platform-admin session, a database credential or the Roy AI Gateway secret.

The PENTAGON API holds the OXCART client ID and one-time client secret. The web tier receives neither. PENTAGON exchanges the credentials at `POST /api/v1/auth/service-token`, receives a five-minute opaque token and uses that token only for the fixed OXCART read-only endpoints. Neither the OXCART client secret nor the access token is returned to the browser, stored in PENTAGON's database, or added to audit metadata.

The connector is pinned to one configured HTTPS origin and one explicit PENTAGON workspace UUID. Every status and evidence request checks the authenticated user's active workspace against that configured workspace. A different workspace receives a not-found response; it cannot discover the configured target or use the service credential.

## Scope

The client requests exactly these OXCART scopes:

- `oxcart.executive_overview.read`
- `oxcart.projects.read`
- `oxcart.work_items.read`

The OXCART service client must have all three scopes granted. The PENTAGON client refuses to call any resource endpoint if the returned token is missing one of them.

The evidence bundle contains:

| OXCART endpoint | Returned fields |
|---|---|
| `GET /api/v1/integrations/pentagon/v1/overview` | Project/work-item totals, status groupings and work-item priority groupings |
| `GET /api/v1/integrations/pentagon/v1/projects?limit=50` | Project ID, name, status, priority and timestamps |
| `GET /api/v1/integrations/pentagon/v1/work-items?limit=50` | Work-item ID, title, type, status, priority, project ID and creation time |

No financial ledger, contract values, budgets, customer records, HR records, personal identifiers, agent prompts, source-code contents, approvals or task dispatch are exposed by this connector. It has no write operation.

## Configuration

Provide the following settings to the PENTAGON API container only:

| Setting | Purpose |
|---|---|
| `PENTAGON_OXCART_BASE_URL` | Fixed OXCART API origin, for example `https://oxcart.example.com` |
| `PENTAGON_OXCART_CLIENT_ID` | Client ID issued by OXCART's service-client administration API |
| `PENTAGON_OXCART_CLIENT_SECRET` | One-time service secret, stored in the deployment secret manager |
| `PENTAGON_OXCART_WORKSPACE_ID` | The single PENTAGON workspace approved to use this OXCART identity |
| `PENTAGON_OXCART_TIMEOUT_SECONDS` | Bounded timeout, 2–30 seconds |

The base URL must be an origin without credentials, path, query string or fragment. Production requires HTTPS. The Compose file injects these values into the API container, not the web container.

Never commit the client secret, place it in a `NEXT_PUBLIC_*` variable, include it in an issue or chat, or paste it into the browser. The example environment file intentionally leaves all values blank.

## Evidence and audit

The PENTAGON API adds an `integration.oxcart.read` audit event after a successful evidence read. The event records the PENTAGON user/workspace context, result counts, source timestamp, retrieval timestamp and correlation ID. It does not record client credentials, bearer tokens or the returned source payload.

The Integrations page reports whether the server-side configuration is present. A configured status is not a verified connection; only a successful resource read verifies that the current OXCART service identity works.

## Activation sequence

1. Merge the OXCART Stage 3 tenancy/RLS stack in its reviewed dependency order, then merge OXCART PR #63. PR #63 is a draft and the existing GitHub runner allocation problem must be cleared before CI can be considered complete.
2. Apply OXCART migration `0019_pentagon_service_identity`; seed `platform.service_clients.manage`; run the OXCART runtime-privilege bootstrap and verify forced RLS on both service identity tables.
3. An authorised OXCART tenant administrator creates a service client for the intended legal organisation and grants only the three listed read scopes. The secret is returned once.
4. Store the client ID and secret in the PENTAGON API deployment secret manager. Set the single PENTAGON workspace UUID and fixed OXCART HTTPS origin.
5. Deploy the PENTAGON client branch through its PR review and CI.
6. In staging, verify successful reads and the negative cases: wrong PENTAGON workspace, missing scope, wrong secret, expired token, revoked client, inactive OXCART tenant, inactive organisation, timeout and upstream error.
7. Confirm read audit events, absence of credentials in logs, and that OXCART's runtime role remains non-owner and NOBYPASSRLS. Only then change the connector's operational status from configured to verified.

The implementation does not provision an OXCART service client, create secrets or activate production connectivity automatically.


## PENTAGON role access

The PENTAGON private OXCART status and evidence routes require `integration.oxcart.read`, assigned only to workspace owners and administrators. Members and viewers may see the generic integration catalogue but do not receive this provider-data permission. The API checks the permission server-side; hiding the panel in the UI is not the security control.

## PENTAGON registry activation gate

The API will not perform an OXCART read solely because environment credentials exist. The selected PENTAGON workspace must match the configured OXCART workspace UUID and contain an active registry record with provider key `oxcart-readonly`, a scoped service identity and a non-secret secret-manager reference. Provider reads additionally require the workspace-scoped `integration.oxcart.read` permission. Generic `integration.read` is insufficient.

The API container receives the OXCART service credentials; the web container does not. Redirects and ambient proxy inheritance are disabled, response bodies are bounded, and only the documented overview/project/work-item evidence is returned. No write endpoint or arbitrary URL input is exposed.

Production OXCART evidence reads and integration activation require recent passkey/MFA verification when production step-up enforcement is enabled, in addition to workspace RBAC and the active registry gate.

The registry's secret reference is governance metadata only; PENTAGON does not dereference it in this increment. The actual client secret must be injected into the API runtime by the approved deployment secret mechanism. No credential is stored in the registry or web tier.
