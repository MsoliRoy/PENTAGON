# Phase 2 — Executive Command Centre

## Scope

The command centre is the first experience layer over the Phase 1 identity foundation. It provides a single executive workspace for Personal Executive Intelligence and Roy AI Group Headquarters while preserving their organisation and membership boundaries.

## Delivered

- Next.js App Router application under apps/web.
- Dark navy, restrained gold and burgundy executive visual system.
- Server-managed login session using HTTP-only cookies.
- Browser JavaScript never receives the raw access token.
- Server-side routes proxy identity, organisation, workspace and active-context requests.
- Workspace selection is verified by the existing FastAPI identity API before activation.
- Responsive command navigation for Overview, Objectives, Agent Workforce, Approvals, Activity, Integrations and Settings.
- Honest empty states for modules whose backend services do not yet exist.
- Containerised frontend service in Docker Compose.
- CI type checking, production build, Compose startup and frontend health verification.

## Security boundary

The browser stores neither the bearer token nor privileged database credentials. The Next.js server stores the short-lived access token in a Secure/HTTP-only cookie in production and forwards it to the internal API. Organisation and workspace selectors are untrusted requests; the identity API must verify active memberships on each context activation. The UI does not imply that a screen being visible grants an operation permission.

## Not yet implemented

- Objective and task persistence/API.
- Agent registry, run scheduler and worker runtime.
- Approval queue, policy evaluation and decision records.
- Audit event stream.
- Integration registry and secret references.
- Refresh-token rotation, MFA, account recovery and session revocation.
- Production deployment, TLS termination, secret rotation and restore drills.

## Local development

At repository root:

~~~bash
cp .env.example .env
docker compose up --build -d
docker compose ps
~~~

The web command centre is available at http://127.0.0.1:3000. The FastAPI service remains internal to the Compose network except for its local development port.

For standalone frontend checks:

~~~bash
cd apps/web
npm install
npm run typecheck
npm run build
~~~

The backend's privileged migration credential is not passed to the running API or web service.
