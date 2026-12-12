# PENTAGON

**Executive Intelligence & Group-Wide AI Orchestration Platform**

PENTAGON is the central intelligence, orchestration and execution-control platform for Roy AI Group. It connects a private Personal Executive environment with a governed Group Headquarters while keeping organisational data and permissions isolated.

## Approved architecture

- Hybrid deployment: local development/light inference with cloud services where required.
- Progressive autonomy: observe, recommend, execute pre-authorised routine work, and escalate consequential decisions.
- Unified command centre with separately scoped personal and corporate workspaces.
- Central orchestration with distributed, permission-bounded execution.
- Modular monolith first; extract services only when justified.

## Implementation status

The repository began empty. Phase 1 is being implemented on `feat/phase-1-foundation`. The initial backend foundation includes identity, verified organisation/workspace context, permissions, PostgreSQL migrations, tenant isolation, health/readiness endpoints, tests and CI.

The current scope is a secure foundation, not a complete autonomous agent platform or production release. See the [implementation audit](docs/engineering/IMPLEMENTATION_AUDIT.md) for what is implemented and what remains unverified.

## Architecture documentation

- [Architecture baseline](docs/architecture/PENTAGON_Architecture_Baseline.md)
- [Engineering master specification](docs/architecture/PENTAGON_Engineering_Master_Specification.md)
- [Engineering implementation pack](docs/architecture/PENTAGON_Engineering_Implementation_Pack_v1.md)
- [Implementation audit](docs/engineering/IMPLEMENTATION_AUDIT.md)

## Development

The initial API uses Python, FastAPI, Pydantic, SQLAlchemy and PostgreSQL. Copy `.env.example` to `.env`, replace all development secrets, then use `compose.yaml` for local development.

## Security baseline

- Organisation and workspace scope is resolved server-side from authenticated identity and active memberships.
- Client-provided scope identifiers are requests only, never proof of authority.
- Deny by default when authentication, scope or permission checks are missing.
- Keep secrets out of source control.
- Apply database row-level security as defence in depth.
- Treat model output and agent tool arguments as untrusted input.
- Require human approval for consequential actions.

## License

Proprietary — Roy AI Group.
