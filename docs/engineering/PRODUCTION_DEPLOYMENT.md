# PENTAGON production deployment (code/config baseline)

This document records the **code-level** production profile. It does not provision
infrastructure, secrets, TLS certificates, DNS, backups, or monitoring. Those
require founder-approved operational decisions.

## Required production configuration

Set `ENVIRONMENT=production` and provide real, separately managed secrets (never
commit `.env`).

Required/validated by `pentagon.core.config.Settings`:

- `DATABASE_URL` — PostgreSQL, `pentagon_app` role, non-loopback host, non-placeholder password.
- `MIGRATION_DATABASE_URL` — PostgreSQL, `pentagon_migrator` role, non-loopback host, distinct non-placeholder password.
- `JWT_SECRET_KEY` — >= 32 chars, non-placeholder.
- `WEBAUTHN_RP_ID` — deployed domain (e.g. `pentagon.example.com`).
- `WEBAUTHN_ORIGIN` — HTTPS origin bound to RP ID (e.g. `https://pentagon.example.com`).
- `REQUIRE_MFA_FOR_SENSITIVE_ACTIONS=true`.
- `ACCESS_TOKEN_MINUTES` <= 30.
- `CORS_ALLOWED_ORIGINS` — empty (default, same-origin proxy) or explicit `https://` origins only.

## Network/TLS (infrastructure decision required)

- Terminate TLS at an approved edge (load balancer/reverse proxy). Do not expose
  plain HTTP beyond loopback/private network.
- Forward only required headers; do not forward untrusted `X-Forwarded-*` except
  from trusted proxy CIDRs (configure edge/proxy accordingly).
- Web container listens on 3000; API on 8000. Keep DB internal (no host publish in production).
- Apply edge rate limiting/WAF and request body limits before the app.

## Compose overlays

- `compose.yaml` — local/dev baseline (binds to loopback, safe defaults).
- `compose.production.yaml` — production overlay (no DB host port, no API host port
  by default, requires env-provided secrets/profile). Use behind an approved TLS
  reverse proxy on the `application` network.

Example (after secrets are provisioned in the environment/secret manager):

```bash
docker compose -f compose.yaml -f compose.production.yaml config
```

Do not run production deploy without founder approval and provisioned secrets.

## Database

- Run migrations with `pentagon_migrator` only (`alembic upgrade head` / migrate service).
- Runtime uses `pentagon_app` (least privilege, RLS enforced).
- Backups/restores require an approved encrypted backup target, retention, and a
  tested restore drill (RPO/RTO documented).

## Workers / model providers

- The advisory worker profile remains opt-in (`worker`).
- Set `PENTAGON_WORKER_TOKEN` only from an approved workspace-scoped credential;
  never commit tokens.
- Model endpoints must be trusted/private and approved before enablement.

## Observability / operations (still required)

- The API and advisory worker emit one JSON object per log line to stderr
  (`timestamp`, `level`, `service`, `logger`, `message`, plus bounded request
  fields such as `correlation_id`, `method`, `path`, `status_code` and
  `duration_ms`). Query strings, request bodies and headers are not logged.
- `PENTAGON_LOG_LEVEL` defaults to `INFO` (configured by the production overlay).
- The API accepts a validated `X-Correlation-ID` (or generates one), returns it
  on the response, and stores it on audit events as `correlation_id`. Use it to
  join request logs and `/api/v1/audit/events` records during incident review.
- Ship structured logs to an approved sink; alert on auth failures, 5xx, worker
  heartbeat loss, approval backlog, DB readiness failures.
- Monitor `/health/live` and `/health/ready` (API) and `/api/health` (web).
- Keep audit export/review process controlled.

## Remaining release gates

Production-ready status still requires: approved TLS/domain, provisioned secrets,
backup/restore drill evidence, monitoring/alerting, worker/model validation (if
enabled), dependency/image provenance policy, and independent security review.

The full founder-input list is tracked in
[docs/engineering/PRODUCTION_READINESS_REGISTER.md](PRODUCTION_READINESS_REGISTER.md).

## Ecosystem integrations (governed read-only connectors)

- The workspace integration registry is a planning catalogue; registering a system
  does not open a connection. Read-only GitHub and OXCART connectors are
  implemented but remain gated on service identity provisioning and staging
  acceptance — see
  [docs/integrations/PHASE_1_REGISTRY_AND_FIRST_CONNECTION_GATES.md](../integrations/PHASE_1_REGISTRY_AND_FIRST_CONNECTION_GATES.md).
