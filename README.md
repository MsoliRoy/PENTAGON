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

The secure identity foundation is implemented and verified. The executive command centre is being added on `feat/phase-1-foundation`. The current application provides authenticated access, membership-verified workspace selection and the command interface; objective, agent, approval and audit backends are still separate delivery milestones.

## Documentation

- [Approved architecture baseline](docs/architecture/PENTAGON_Architecture_Baseline.md)
- [Phase 1 local development guide](docs/engineering/PHASE_1_FOUNDATION.md)
- [Phase 2 command centre guide](docs/engineering/PHASE_2_COMMAND_CENTRE.md)
- [Implementation audit](docs/engineering/IMPLEMENTATION_AUDIT.md)

## Development

From the repository root, configure a local `.env` and run:

~~~bash
docker compose up --build -d
~~~

The command centre is served at http://127.0.0.1:3000. The FastAPI service is available locally at http://127.0.0.1:8000 for development.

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
