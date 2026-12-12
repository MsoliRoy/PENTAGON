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

The repository began empty. Phase 1 is being implemented on the feature branch feat/phase-1-foundation. The initial backend foundation includes identity, verified organisation/workspace context, permissions, PostgreSQL migrations, tenant isolation, health/readiness endpoints, tests and CI.

The current scope is a secure foundation, not a complete autonomous agent platform or production release. See the implementation audit for implemented components and remaining release gates.

## Documentation

- [Approved architecture baseline](docs/architecture/PENTAGON_Architecture_Baseline.md)
- [Phase 1 local development guide](docs/engineering/PHASE_1_FOUNDATION.md)
- [Implementation audit](docs/engineering/IMPLEMENTATION_AUDIT.md)

## Development

The initial API uses Python, FastAPI, Pydantic, SQLAlchemy and PostgreSQL. Follow the Phase 1 guide to configure and run the local stack.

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
