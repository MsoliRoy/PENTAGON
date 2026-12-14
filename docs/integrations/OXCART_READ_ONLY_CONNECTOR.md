# OXCART read-only connector — PENTAGON

**Status:** server-side client implemented on `integration/oxcart-readonly-service-client-v1`; not activated, not exposed through a public PENTAGON route, and not yet end-to-end validated.

## Contract

The client consumes the OXCART service-identity API documented in OXCART's
`docs/integrations/PENTAGON_SERVICE_IDENTITY.md`.

| Permission scope | OXCART endpoint | PENTAGON client method |
|---|---|---|
| `oxcart.executive_overview.read` | `GET /api/v1/integrations/pentagon/v1/overview` | `executive_overview()` |
| `oxcart.projects.read` | `GET /api/v1/integrations/pentagon/v1/projects` | `projects(limit=...)` |
| `oxcart.work_items.read` | `GET /api/v1/integrations/pentagon/v1/work-items` | `work_items(limit=...)` |

The PENTAGON client sends one requested scope per token exchange. It rejects a
token response that returns any other scope, validates every response against
strict Pydantic models, caps list reads at 100 records, and retries a resource
read only once after a 401 by obtaining a fresh token.

## Credential and transport controls

The optional settings are server-side only:

- `PENTAGON_OXCART_BASE_URL`: OXCART API base ending in `/api/v1`.
- `PENTAGON_OXCART_CLIENT_ID`: the dedicated OXCART service-client ID.
- `PENTAGON_OXCART_CLIENT_SECRET`: the one-time secret returned by OXCART.

All three must be configured together. Non-loopback HTTP is rejected; production
requires HTTPS. The HTTP client has bounded connect/read timeouts, bounded
connection pools, redirects disabled, environment proxy inheritance disabled,
and TLS verification left enabled. Errors intentionally omit remote response
bodies, credentials and tokens. Access tokens are held in process memory for
less than their five-minute lifetime and are not persisted.

Example use from trusted server-side code:

```python
from pentagon.integrations.oxcart import OxcartClient

async with OxcartClient() as oxcart:
    overview = await oxcart.executive_overview()
```

Do not place any OXCART credential in a `NEXT_PUBLIC_*` variable, browser
cookie, user JWT, agent prompt, repository, issue or audit event.

## Multi-tenant activation gate

An OXCART service client is immutably bound to one OXCART tenant and legal
organisation. PENTAGON independently scopes users to an organisation and
workspace. The current configuration is deliberately a single-service-client
transport setting; it is **not** a tenant mapping mechanism.

Consequently this branch does not add a general user-facing route, does not
inject OXCART data into workspace context, and does not let agents act on the
connector. Before exposing data, implement and review an explicit
PENTAGON-organisation/workspace-to-OXCART-tenant/legal-organisation mapping,
store secret references in a managed secret provider, and enforce mapping
authorization on every request. A missing, inactive or ambiguous mapping must
deny access. Never use a single global OXCART credential to serve multiple
PENTAGON organisations.

## Non-goals

The connector supports read-only overview, project metadata and work-item
metadata. It contains no OXCART write methods, no dispatch/approval methods,
no database connection, no human OXCART JWT reuse and no Roy AI credential.
No live OXCART credential is provisioned by this branch.

## Validation still required

Run PENTAGON unit tests and lint on this branch, then test against a disposable
OXCART tenant/client after the OXCART API stack is deployed in a controlled
environment. Acceptance must cover token issuance, exact scope attenuation,
expiry, revocation, 401 refresh, 403 denial, tenant/org binding, rate limits,
audit attribution, redirect rejection and credential/log leakage. Do not
enable AI execution or production integration until these checks and the
cross-system tenant mapping review are complete.
