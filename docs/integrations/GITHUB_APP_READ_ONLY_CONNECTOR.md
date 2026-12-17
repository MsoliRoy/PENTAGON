# PENTAGON — Read-only GitHub App connector

## Status

**Implementation:** committed on `integration/github-app-readonly`  
**Credential provisioning:** not completed by this change  
**Live connection:** not yet verified  
**Access mode:** read-only

The connector is a server-side GitHub App integration. It does not accept a personal access token, a user's browser token or a credential borrowed from another product.

## Read boundary

The initial connector exposes two evidence surfaces:

- Pull-request metadata: number, title, state, draft/merged state, source and target branches, timestamps and a canonical GitHub URL.
- Actions workflow metadata: workflow name, event, status/conclusion, branch, timestamps and a canonical GitHub URL.

Pull-request bodies, comments, review contents, user profiles, source files, repository secrets, workflow logs and artifact contents are not retrieved or returned by this increment.

For each read, PENTAGON:

1. Checks the requested `owner/repository` against a server-side allowlist.
2. Signs a short-lived GitHub App JWT.
3. Requests a short-lived installation token scoped to that single repository and only the permission needed for the request (`pull_requests:read` or `actions:read`).
4. Calls the fixed GitHub API origin with bounded timeouts and no redirects.
5. Filters the response to the explicit metadata schema.
6. Records an audit event with provider, operation, repository, result count and correlation ID. No token or source payload is written to the audit log.

There are no write methods. A request for an unallowlisted repository is rejected before a network request is made. GitHub error bodies are not passed back to the caller.

## Configuration

Provide these values to the PENTAGON API process only:

| Setting | Purpose |
|---|---|
| `PENTAGON_GITHUB_APP_ID` | Numeric GitHub App ID |
| `PENTAGON_GITHUB_INSTALLATION_ID` | Numeric installation ID |
| `PENTAGON_GITHUB_APP_PRIVATE_KEY` | App private key in PEM format |
| `PENTAGON_GITHUB_ALLOWED_REPOSITORIES` | Comma-separated exact `owner/repository` allowlist |
| `PENTAGON_GITHUB_TIMEOUT_SECONDS` | Per-request timeout, 2–30 seconds |

Create a dedicated GitHub App for PENTAGON. Grant only the repository permissions needed for this first read surface: Pull requests (read) and Actions (read); the standard repository metadata permission is also required by GitHub. Install it only on the approved repositories. Do not grant Contents write, Administration, Actions write, Issues write, Commit statuses write or any other write permission.

The private key must be injected through the deployment secret manager. Do not commit it, put it in a frontend environment variable, expose it through the status endpoint, include it in support bundles or copy it into an audit record. The example environment file intentionally leaves all credential values blank.

## API surface

All routes require the active workspace's `integration.read` permission and a valid PENTAGON user session.

- `GET /api/v1/integrations/github/status`
- `GET /api/v1/integrations/github/{owner}/{repo}/pull-requests?state=open&per_page=25`
- `GET /api/v1/integrations/github/{owner}/{repo}/workflow-runs?per_page=25`

The status response reports only whether the complete credential configuration is present and which repositories are allowlisted. `credentials_configured` does not imply a successful authentication or a verified connection; a live read must succeed first.

Each read response includes `source=github`, the repository and `retrieved_at`. Source timestamps remain separate from retrieval time.

## Activation and acceptance still required

- Create the dedicated GitHub App, install it on the approved repositories and provision the App ID, installation ID and private key through the deployment secret manager.
- Verify that the App's installed permissions match the permissions requested by the connector.
- Confirm the allowlist with the repository owner; start with PENTAGON and OXCART repositories only where access is explicitly approved.
- Run staging acceptance for successful reads, revoked installation, missing permissions, unallowlisted repositories, GitHub rate limits and upstream outages.
- Add the platform-wide API rate limiter and monitoring/alerting before production rollout.
- Complete an independent security review and verify that the GitHub App installation is not broader than the approved repository set.

This connector is an evidence reader. It does not authorize mission execution, approve a pull request, merge code, dispatch an OXCART task or trigger a workflow.


## PENTAGON role access

The private GitHub status, pull-request and workflow-run endpoints require `integration.github.read`, assigned only to PENTAGON workspace owners and administrators. The generic `integration.read` permission for viewing the integration catalogue does not grant access to private repository evidence.

## PENTAGON registry activation gate

The API will not perform a GitHub read solely because server-side credentials exist. The selected PENTAGON workspace must also contain an active registry record with provider key `github-readonly`, a scoped service identity and a non-secret secret-manager reference. Provider reads additionally require the workspace-scoped `integration.github.read` permission. Generic `integration.read` is insufficient.

The GitHub App installation token is requested for one allowlisted repository and one read-only permission set. The token response is checked for read-only permissions. No PAT, user OAuth token, write scope, source-file retrieval, issue/comment retrieval or webhook subscription is enabled.

Production provider reads and integration activation are step-up actions: when production MFA enforcement is enabled, the authenticated session must carry a recent passkey/MFA verification. This is in addition to workspace RBAC and the active registry gate.

The registry's secret reference is governance metadata only; PENTAGON does not dereference it in this increment. The actual App private key must be injected into the API runtime by the approved deployment secret mechanism. No key is stored in the registry or web tier.

The App installation and repository allowlist are bound to one explicit PENTAGON workspace UUID (`PENTAGON_GITHUB_WORKSPACE_ID`). The API rejects GitHub status, pull-request and workflow-run reads from every other workspace, even if that workspace creates its own registry entry. Multi-workspace sharing requires a separate reviewed mapping design; a global repository allowlist is not treated as a tenant boundary.
