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

This repository is being bootstrapped from an empty GitHub repository. The first engineering slice is the secure foundation: identity, verified organisation/workspace context, permissions, PostgreSQL migrations, tenant isolation and health/readiness checks.

No production functionality should be inferred from the architecture documents alone.

## Architecture documentation

- `docs/architecture/PENTAGON_Engineering_Master_Specification.md`
- `docs/architecture/PENTAGON_Engineering_Implementation_Pack_v1.md`
- `docs/engineering/IMPLEMENTATION_AUDIT.md` (to be produced during repository reconnaissance)

## Development

The initial API scaffold will use Python, FastAPI, Pydantic, SQLAlchemy and PostgreSQL. See `.env.example` and `compose.yaml` once the Phase 1 foundation is added.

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