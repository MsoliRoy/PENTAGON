# Phase 1 Foundation — Local Development

This guide covers the first backend foundation only. It does not deploy PENTAGON to production or enable autonomous agents.

## Requirements

- Docker Engine with Docker Compose plugin.
- Git.
- Access to the MsoliRoy/PENTAGON repository.

## 1. Configure local secrets

Copy .env.example to .env.

Replace all placeholder values in .env. Use distinct, strong values for PENTAGON_DB_PASSWORD, PENTAGON_APP_DB_PASSWORD and JWT_SECRET_KEY.

Do not commit .env. The migration database credential is privileged and is injected only into the one-shot migrate service. The running API receives only the separate pentagon_app runtime credential.

## 2. Start the local stack

~~~bash
docker compose up --build -d
docker compose ps
docker compose logs -f api
~~~

PostgreSQL is exposed only on the local loopback interface at port 5433; the API is exposed on local port 8000. A one-shot migrate service applies Alembic migrations and must complete successfully before the API starts. The API container never receives the migration database credential.

## 3. Provision the first owner

Public sign-up is intentionally disabled. Provision the first owner in a separate one-shot container using the privileged migration service:

~~~bash
docker compose run --rm migrate python -m scripts.provision_owner
~~~

The command prompts for owner email, display name and password. It provisions two separate scopes:
- Personal organisation with the Executive Office workspace.
- Roy AI Group with the Group Headquarters workspace.

Keep the initial credentials in a password manager. Do not add them to source control or logs.

## 4. Check service health

~~~bash
curl http://127.0.0.1:8000/health/live
curl http://127.0.0.1:8000/health/ready
~~~

Interactive API documentation is available at http://127.0.0.1:8000/docs in non-production environments.

## 5. Authenticate and select a workspace

Request an access token:

~~~bash
curl -X POST http://127.0.0.1:8000/api/v1/auth/token \
  -H 'Content-Type: application/json' \
  -d '{"email":"OWNER_EMAIL","password":"OWNER_PASSWORD"}'
~~~

Use the returned bearer token to discover authorised organisations:

~~~bash
curl http://127.0.0.1:8000/api/v1/organisations \
  -H 'Authorization: Bearer ACCESS_TOKEN'
~~~

List workspaces in an organisation:

~~~bash
curl http://127.0.0.1:8000/api/v1/organisations/ORGANISATION_ID/workspaces \
  -H 'Authorization: Bearer ACCESS_TOKEN'
~~~

Read the verified active context:

~~~bash
curl http://127.0.0.1:8000/api/v1/context \
  -H 'Authorization: Bearer ACCESS_TOKEN' \
  -H 'X-Organisation-ID: ORGANISATION_ID' \
  -H 'X-Workspace-ID: WORKSPACE_ID'
~~~

The organisation and workspace headers select a requested context; they do not grant access. The API verifies active memberships before constructing the request context.

## 6. Run tests

~~~bash
pip install -e '.[dev]'
ruff check .
pytest -q
~~~

The GitHub Actions workflow additionally creates a PostgreSQL 17 service, provisions the restricted app role, applies migrations and executes the PostgreSQL RLS isolation test.

## Current limitations

- No Next.js command-centre frontend yet.
- No refresh-token rotation, session revocation or MFA yet.
- Runtime database writes for identity and workspace administration are not opened.
- No objective/task orchestrator or agent runtime yet.
- Production secrets, TLS, backups, restore drills and deployment topology remain separate release gates.

Never use the local fallback secrets in a production environment.
