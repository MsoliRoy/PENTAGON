# PENTAGON — Production implementation runbook

**Status:** Implementation guide for the blocked launch gates in
`docs/engineering/PRODUCTION_READINESS_REGISTER.md`.
**Audience:** Founder / authorised operator.
**Prepared:** 16 December 2026.

This runbook turns the 23 blocked gates into ordered, step-by-step procedures.
It is dependency-ordered: later phases assume earlier phases are complete.

## How to use this runbook

- Each phase closes specific register IDs (e.g. `D-01`, `S-01`).
- **Decision needed** — a choice only you can make; record it before starting.
- **You do this** — steps that must be run in a provider console or browser by a
  human with the relevant account; the platform cannot do them for you.
- **Run on the host** — commands to run on the production VM via SSH.
- **Verification** — the check that proves the gate is actually closed.
- Recommended defaults are given for a self-hosted, single-VM Docker Compose
  deployment (matching the existing `compose.yaml` / `compose.production.yaml`
  baseline). Alternatives are listed; do not treat a listed alternative as an
  endorsement — choose one and stick to it.

Every secret, domain, account and endpoint value below is a **placeholder**.
Replace it with real, founder-approved values. Never commit real values.

---

## Phase 0 — Compute platform and network segmentation (R-01)

**Closes:** R-01

### Decision needed
- Host: a dedicated Linux VM (recommended: Ubuntu 24.04 LTS, ≥ 2 vCPU / 4 GB RAM
  to start) vs. a managed container service.
- Public exposure: single public IP with the reverse proxy as the only listener
  on 80/443; everything else private.

### Steps (Run on the host)

1. Provision the VM and DNS A record for the domain chosen in Phase 1.

2. Install Docker Engine + Compose plugin (Ubuntu):
   ```bash
   curl -fsSL https://get.docker.com | sh
   docker --version && docker compose version
   ```

3. Create a dedicated unprivileged service account to run PENTAGON (not root):
   ```bash
   sudo useradd --create-home --shell /bin/bash --system pentagon
   sudo usermod -aG docker pentagon
   ```

4. Deploy from the repository (in `/opt/pentagon`):
   ```bash
   sudo mkdir -p /opt/pentagon && sudo chown pentagon:pentagon /opt/pentagon
   git clone https://github.com/MsoliRoy/PENTAGON.git /opt/pentagon
   cd /opt/pentagon && git checkout feat/integrations-first-production
   ```

5. Confirm the production overlay removes all host port publishing (defence in
   depth — only the edge proxy listens publicly):
   ```bash
   docker compose -f compose.yaml -f compose.production.yaml config | grep -c published:  # expect 0
   ```

### Verification
- `docker info` reports the Compose plugin.
- `docker compose ... config` shows no host `ports` in the production overlay.
- The VM exposes only 22 (SSH), 80 and 443 to the internet.

---

## Phase 1 — Domain, TLS and WebAuthn binding (D-01, D-02)

**Closes:** D-01, D-02

### Decision needed
- Production domain for the command centre, e.g. `pentagon.<your-domain>`.
- TLS method: Caddy (recommended, automatic Let's Encrypt) or nginx + certbot.

### Steps (Run on the host — Caddy path)

1. Register the domain and point its A/AAAA record at the VM's public IP.

2. Run Caddy as a small reverse proxy container. `Caddyfile`:
   ```caddyfile
   pentagon.YOUR-DOMAIN {
       reverse_proxy pentagon-web:3000
       header {
           -Server
           X-Content-Type-Options nosniff
           X-Frame-Options DENY
       }
   }

   api.pentagon.YOUR-DOMAIN {
       reverse_proxy pentagon-api:8000
   }
   ```

3. Add Caddy to the compose `application` network so it can reach `web`/`api`.

4. Point `WEBAUTHN_RP_ID` and `WEBAUTHN_ORIGIN` at the new domain in the
   production environment (see Phase 2 for where secrets live):
   ```
   WEBAUTHN_RP_ID=pentagon.YOUR-DOMAIN
   WEBAUTHN_ORIGIN=https://pentagon.YOUR-DOMAIN
   ```

5. The API enforces this at startup; a mismatch fails fast. Do **not** disable
   the check — fix the value.

### Verification
- `curl -I https://pentagon.YOUR-DOMAIN` returns a valid cert and the security
  headers (`X-Content-Type-Options`, `X-Frame-Options`).
- The API container starts without a WebAuthn validation error.
- A WebAuthn ceremony succeeds from the HTTPS origin (register a passkey in
  Settings) — this proves RP ID/origin are correct end-to-end.

---

## Phase 2 — Secrets manager, provisioning and rotation (S-01, S-02, S-03)

**Closes:** S-01, S-02, S-03

### Decision needed
- Secret delivery method (pick one):
  - **A — Host env file** (pragmatic start): a root-only `.env` (mode `600`) in
    `/opt/pentagon`, injected by Compose. Simple, but rotation is manual.
  - **B — HashiCorp Vault / cloud secrets manager** (recommended for long term):
    secrets are injected at deploy time and rotated centrally.

### Steps (Run on the host)

1. Generate strong, unique secrets (do not reuse dev values):
   ```bash
   openssl rand -base64 48   # JWT_SECRET_KEY (>=32 chars)
   openssl rand -base64 32   # PENTAGON_DB_PASSWORD (migrator)
   openssl rand -base64 32   # PENTAGON_APP_DB_PASSWORD (app role)
   ```

2. Create the production env file (path A) or load into the secret store (path B):
   ```bash
   sudo install -m 600 /dev/null /opt/pentagon/.env
   sudo tee -a /opt/pentagon/.env >/dev/null <<'EOF'
   ENVIRONMENT=production
   JWT_SECRET_KEY=REPLACE
   DATABASE_URL=postgresql+asyncpg://pentagon_app:REPLACE@db:5432/pentagon
   MIGRATION_DATABASE_URL=postgresql+asyncpg://pentagon_migrator:REPLACE@db:5432/pentagon
   WEBAUTHN_RP_ID=pentagon.YOUR-DOMAIN
   WEBAUTHN_ORIGIN=https://pentagon.YOUR-DOMAIN
   REQUIRE_MFA_FOR_SENSITIVE_ACTIONS=true
   CORS_ALLOWED_ORIGINS=https://pentagon.YOUR-DOMAIN
   EOF
   ```

3. Record a rotation schedule and owner for every secret (JWT, DB roles, GitHub
   App key, OXCART secret, worker token). Rotate on a fixed cadence and on any
   suspected exposure. A helper is committed at `scripts/rotate-secrets.sh`:
   ```bash
   scripts/rotate-secrets.sh plan          # dry run
   scripts/rotate-secrets.sh rotate-all    # JWT + DB roles
   ```

4. Create a separate set for each environment (dev / staging / production). Never
   share a credential across environments.

### Verification
- `docker compose -f compose.yaml -f compose.production.yaml config` succeeds
  with the real secrets.
- The API container starts (the config validation rejects placeholders/loopback).
- `.env` is `-rw-------` and is not in the repo (`git check-ignore .env`).

---

## Phase 3 — Database, backups and migration control (B-01, B-02, B-03)

**Closes:** B-01, B-02, B-03

### Decision needed
- PostgreSQL host: managed (RDS/Cloud SQL/Neon) **or** the compose `db` service
  on a persistent volume.
- Backup target (object storage / managed snapshot) + retention + RPO/RTO.

### Steps (Run on the host)

1. Confirm the role split already enforced by migrations: runtime uses
   `pentagon_app`, migrations use `pentagon_migrator`, never `postgres`/superuser.

2. Backups (compose-Postgres path) — use the committed helper
   `scripts/backup.sh` (nightly `pg_dump`, retention, optional upload hook):
   ```bash
   PENTAGON_BACKUP_DIR=/opt/pentagon/backups scripts/backup.sh
   ```
   Schedule with `cron`. Point `PENTAGON_UPLOAD_HOOK` at a script that uploads to
   the approved encrypted target.

3. **Tested restore drill** (this is what actually closes the gate — a backup
   you have not restored is not a backup), using `scripts/restore.sh`:
   ```bash
   scripts/restore.sh /opt/pentagon/backups/pentagon-<STAMP>.dump.gz --confirm-production
   ```
   Record the result (time, rows, errors) as evidence.

4. Migration control: run `alembic upgrade head` only via the `migrate` service
   or explicitly as `pentagon_migrator`. Review each migration before applying;
   destructive changes require founder approval.

### Verification
- A restore drill has run successfully against a clean database, with a dated
  record of RPO/RTO.
- Runtime connects as `pentagon_app` only (check `current_user` in a session).
- No superuser/owner credentials are used by the application.

---

## Phase 4 — Observability: logs, metrics and alerting (O-01, O-02, O-03)

**Closes:** O-01, O-02, O-03

### Decision needed
- Sink: self-hosted **Grafana + Loki + Prometheus** (recommended here) or a cloud
  provider (DataDog/CloudWatch/etc.).

### Steps (Run on the host)

1. PENTAGON already emits one JSON object per log line to stderr with
   `correlation_id`, method, path, status and duration. A committed stack ships
   them to Loki (`compose.observability.yaml` + `infrastructure/observability/*`):
   ```bash
   docker compose -f compose.yaml -f compose.observability.yaml up -d
   ```

2. Scrape the API's `/health/ready` and `/health/live` with the bundled blackbox
   probe; use `node_exporter` for host metrics.

3. Define alerts. Host/API rules are committed in
   `infrastructure/observability/alerts.rules.yml`. Log-based alerts run in
   Grafana (Loki datasource) with these LogQL queries:

   - **5xx spike** — `sum(rate({service="pentagon-api"} |~ "http_request" | status_code=~"5.." [5m])) > 1`
   - **Auth failures** — `sum(rate({service="pentagon-api"} |~ "auth" |~ "401|failed|Invalid" [5m])) > 1`
   - **Worker heartbeat loss** — alert when no `heartbeat` log from
     `{service="pentagon-executor"}` for N minutes.
   - **Approval backlog** — a DB/audit probe for unresolved `approval.read`
     records older than the TTL.
   - **DB readiness failure** — the `blackbox-api-ready` probe already covers this.

4. Write the on-call/runbook: escalation contacts, what each alert means, and the
   recovery step. Link it from the alert notification body.

### Verification
- A log line can be traced from a request's `X-Correlation-ID` to the same ID in
  `/api/v1/audit/events` in the sink.
- Triggering a synthetic 500 fires an alert to the configured channel.

---

## Phase 5 — Edge controls (R-02)

**Closes:** R-02

### Decision needed
- WAF: none (proxy only) vs. Cloudflare vs. ModSecurity in front of Caddy/nginx.

### Steps (Run on the host)

1. Caddy/nginx already terminates TLS. A committed Caddyfile is at
   `infrastructure/edge/Caddyfile` (see `infrastructure/edge/README.md`); add
   rate limiting and body limits there (Caddy `rate_limit` or nginx `limit_req`).

2. Restrict forwarded headers: only forward `X-Forwarded-*` from the trusted
   proxy; the API only honours `trusted_proxy_cidrs` you configure.

3. If a WAF is used, enable its bot/OWASP ruleset in monitoring mode first, then
   block mode after a week without false positives.

### Verification
- Burst requests from one IP are throttled.
- Oversized request bodies are rejected at the edge (not only at the app).

---

## Phase 6 — Supply chain: registry, provenance, scanning (C-01, C-02, C-03)

**Closes:** C-01, C-02, C-03

### Decision needed
- Registry: GitHub Container Registry (GHCR, recommended here) or another.
- Signing key custody.

### Steps (Run on the host / CI)

1. A committed release workflow `.github/workflows/ci-release.yml` builds the API
   and web images on version tags (or manual dispatch), pushes them to GHCR
   tagged by SHA, generates an SPDX SBOM, keyless-signs with cosign (GitHub OIDC),
   and fails on CRITICAL/HIGH Trivy findings. Enable it by setting
   **Settings → Actions → General → Workflow permissions → Read and write**.

2. Generate an SBOM and sign each image (handled by the workflow above):
   ```bash
   syft packages docker:ghcr.io/ORG/pentagon-api:SHA -o spdx-json > api.sbom.json
   cosign sign --key cosign.key ghcr.io/ORG/pentagon-api:SHA
   ```

3. Add vulnerability scanning to CI (Trivy) and fail the build on critical CVEs
   (with a documented, approved exception path).

4. Enable Dependabot/renovate for dependency update PRs and a recurring review
   cadence with a named owner.

5. Commission the **independent security review / penetration test** and schedule
   it; record findings and their remediation.

### Verification
- CI produces a signed image + SBOM and blocks critical CVEs.
- The security review report is delivered and its High/Critical findings closed.

---

## Phase 7 — Model provider for the advisory worker (M-01, M-02)

**Closes:** M-01, M-02

### Decision needed
- Endpoint: the Roy AI Platform gateway (existing) or another approved provider.
- Whether the advisory worker is enabled at launch.

### Steps

1. Qualify the model for the required capability with evidence (the target
   architecture records that the current legacy `qwen2.5:0.5b` route is **not**
   qualified — do not treat it as the production model).

2. Configure `PENTAGON_MODEL_BASE_URL` / `PENTAGON_MODEL_NAME` to the approved
   endpoint, and issue a workspace-scoped worker credential in Agent Workforce.

3. Set the worker token via the secret path (Phase 2); never commit it.

4. If the worker is not enabled at launch, leave the `worker` profile stopped and
   note it in the release record — it is opt-in.

### Verification
- A live advisory run returns structured, validated output against the approved
  endpoint, with telemetry recorded in the usage ledger.

---

## Phase 8 — Governed integrations (I-01, I-02, I-03)

**Closes:** I-01, I-02, I-03

### I-01 — GitHub App read-only connector (You do this)

1. In GitHub → Settings → Developer settings → GitHub Apps → **New GitHub App**.
2. Set webhook to disabled; permissions: `Pull requests: Read-only`, `Actions: Read-only`.
3. Install the App **only** on the approved repositories.
4. Generate a private key and record: App ID, Installation ID, private key (PEM),
   and the comma-separated `owner/repo` allowlist.
5. Feed them into the secret path (Phase 2):
   ```
   PENTAGON_GITHUB_APP_ID=...
   PENTAGON_GITHUB_INSTALLATION_ID=...
   PENTAGON_GITHUB_APP_PRIVATE_KEY=...
   PENTAGON_GITHUB_ALLOWED_REPOSITORIES=owner/repo-a,owner/repo-b
   ```
6. Verify: `/api/v1/integrations/github/status` returns `configured`, and a
   pull-request read for an allowlisted repo returns data.

### I-02 — OXCART read-only service client (You do this)

1. In OXCART, provision a **dedicated read-only service identity** (client ID +
   secret) scoped to the three evidence scopes
   (`oxcart.executive_overview.read`, `oxcart.projects.read`, `oxcart.work_items.read`).
2. Publish a versioned machine-to-machine contract; do **not** reuse human-session
   routes.
3. Bind it to one PENTAGON workspace UUID and feed it via Phase 2:
   ```
   PENTAGON_OXCART_BASE_URL=...
   PENTAGON_OXCART_CLIENT_ID=oxc_...
   PENTAGON_OXCART_CLIENT_SECRET=oxcart_cs_...
   PENTAGON_OXCART_WORKSPACE_ID=<workspace uuid>
   ```
4. Verify: `/api/v1/integrations/oxcart/status` returns `configured`, and
   `/api/v1/integrations/oxcart/evidence` returns bounded read-only evidence.

### I-03 — Other systems
EVA, ORBIT, Roy AI, HANAWI, USSD and trading remain gated per
`docs/integrations/PHASE_1_REGISTRY_AND_FIRST_CONNECTION_GATES.md`. Do not enable
them without their documented gate steps (identity, contract, data class, consent).

### Verification
- Each connector's `/status` endpoint reports configured, and its read endpoint
  returns bounded data; cross-tenant negative tests pass in staging.

---

## Phase 9 — Account recovery and access governance (A-01, A-02)

**Closes:** A-01, A-02

### Steps

1. **Account recovery** — define and test the process for a user who loses their
   password and all recovery codes: verified support identity check, then
   `scripts/provision_owner.py` or an equivalent admin-led reset. Record the
   audit trail for every recovery.

2. **Access governance** — define who may be granted `is_platform_admin`, require
   founder approval for each grant, and review privileged access on a fixed cadence.

### Verification
- A tabletop/drill of the recovery process completes with audit evidence.
- The platform-admin list is reviewed and current.

---

## Definition of done for production launch

A phase is **not done** until its Verification step passes and the evidence is
recorded. When all 23 register items are closed, complete a final read-through of
`docs/engineering/PRODUCTION_DEPLOYMENT.md` and the security review, then (and
only then) record the service as production-ready.

> Reminder: production deployment and any of the steps above that involve
> external provisioning, spending or secret material require founder approval and
> are performed by the operator — the platform code does not self-provision them.
