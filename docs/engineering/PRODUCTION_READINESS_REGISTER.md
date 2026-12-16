# PENTAGON — Production readiness register

**Status:** DRAFT — code baseline reconciled; production launch blocked on the
founder-provided inputs and approvals below.

Step-by-step implementation procedures for every blocked item live in
[`docs/operations/PRODUCTION_IMPLEMENTATION_RUNBOOK.md`](../operations/PRODUCTION_IMPLEMENTATION_RUNBOOK.md).

This register lists every operational decision or input that must be supplied by
the founder (or an authorised operator) before PENTAGON can be considered
production-ready. It deliberately does not invent values. No item may be marked
done until the corresponding evidence exists.

| # | Gate | Required founder decision / input | Blocked on |
|---|---|---|---|
| D-01 | Production domain & TLS | One or more domains for the command centre and API; TLS certificate issuance/renewal (ACME or managed provider). | Founder |
| D-02 | WebAuthn binding | `WEBAUTHN_RP_ID` = deployed domain, `WEBAUTHN_ORIGIN` = HTTPS origin bound to that RP ID. | D-01 |
| S-01 | Secrets manager | Approved secret manager (e.g. Vault, cloud secrets manager) and delivery path to containers. | Founder |
| S-02 | Secret rotation | Rotation policy + procedure for JWT secret, DB migrator/app passwords, GitHub App private key, OXCART client secret, worker token. | S-01 |
| S-03 | Environment separation | Provisioned dev/test/staging/production secret sets; no shared credentials. | Founder |
| B-01 | Database hosting | Approved PostgreSQL host (managed or VM) with `pentagon_migrator` / `pentagon_app` role split. | Founder |
| B-02 | Backups & restore | Encrypted backup target, retention, RPO/RTO, and a **tested** restore drill with evidence. | Founder |
| B-03 | Migration control | Process to run `alembic upgrade head` as migrator only; no destructive migrations without approval. | Founder |
| O-01 | Log sink | Approved structured-log sink (e.g. Loki/CloudWatch/DataDog) with retention. | Founder |
| O-02 | Metrics & alerting | Alert rules for auth failures, 5xx, worker heartbeat loss, approval backlog, DB readiness. | O-01 |
| O-03 | Incident response | On-call/runbook for the API, web and worker; escalation contacts. | Founder |
| M-01 | Model provider | Approved private model endpoint for the advisory worker, with qualification evidence. | Founder |
| M-02 | Worker enablement | Decision whether the advisory worker is enabled at launch (opt-in); token issuance/rotation. | M-01 |
| I-01 | GitHub App | Create a PENTAGON GitHub App, install on an explicit allowlisted repository set, configure App ID / installation ID / private key. | Founder |
| I-02 | OXCART client | Provision a dedicated read-only OXCART service identity + versioned contract, and bind it to one PENTAGON workspace. | Founder |
| I-03 | Other systems | EVA, ORBIT, Roy AI, HANAWI, USSD, trading remain gated per `docs/integrations/PHASE_1_REGISTRY_AND_FIRST_CONNECTION_GATES.md`. | Founder |
| C-01 | Image & supply chain | Container registry, image digest pinning/SBOM/signing, dependency provenance and vuln-scanning CI gate. | Founder |
| C-02 | Security review | Independent security review / threat model / penetration test sign-off. | Founder |
| C-03 | Dependency policy | Recurring dependency + vulnerability review cadence and ownership. | Founder |
| R-01 | Compute platform | Approved container host/platform (Compose on VM, managed container service, or Kubernetes) and network segmentation (public web / private API / internal DB). | Founder |
| R-02 | Edge controls | TLS-terminating proxy, rate limiting/WAF, request body limits. | R-01 |
| A-01 | Account recovery | Verified password-reset / support recovery for a lost password + all recovery codes. | Founder |
| A-02 | Access & roles | Approval process for platform-admin grants and privileged access. | Founder |

## Items delivered in code (no further founder input required)

- Integrations-first reconciliation: Mesa simulation/foresight subsystem retired;
  governed workspace integration registry plus read-only GitHub App and OXCART
  service clients adopted.
- D-01/D-02/D-11 security remediations (bootstrap script executable; scope-aware
  RBAC; unused `memory.*` permission surface removed).
- P0 production profile: config validation, security headers, CORS allowlist,
  login throttling, deterministic builds and the `compose.production.yaml` overlay.
- Structured JSON logs and audit correlation IDs (`X-Correlation-ID`).
- Human-readable audit actor labels and session device descriptions.
- Operating policy: `ENGINEERING_CONSTITUTION.md`, `AI_ENGINEERING_OPERATING_MODEL.md`,
  `AGENTS.md` and OpenCode/Claude agent permissions.

## Verification recorded

- `ruff check .` — pass.
- Backend suite (disposable PostgreSQL, `alembic upgrade head`): **99 passed**.
- Web `npm ci && npm run typecheck && npm run build`: pass.
- `docker compose config --quiet` (base) and production overlay (with placeholder
  WebAuthn origin): pass.

Remote CI status is not asserted here (no local `gh`); it must be confirmed on the
pull request before merge.
