@docs/engineering/ENGINEERING_CONSTITUTION.md
@docs/engineering/AI_ENGINEERING_OPERATING_MODEL.md

# Repository operating instructions — PENTAGON

## Mission and architecture
PENTAGON is the executive intelligence and group-wide AI orchestration platform. Preserve its separate personal and corporate workspaces, tenant/workspace boundaries, central orchestration with permission-bounded distributed execution, and modular-monolith-first architecture.

The repository contains a FastAPI/Python API, PostgreSQL identity/control plane, Next.js command centre, and optional advisory/simulation workers. Confirm exact versions and commands from source and CI before acting.

## Non-negotiable runtime boundary
- Agent registry entries are advisory metadata; registering or activating an agent does not start a worker or grant tools.
- The advisory worker returns structured written analysis and usage telemetry only. Do not add shell, browser, database, integration or side-effect tools without a separately approved architecture and security gate.
- Preserve disposable-process/resource limits, credential isolation, network segmentation and workspace-scoped credentials. Do not represent process containment as a hostile-code sandbox.
- Revalidate authority, workspace membership, policy and approval at every consequential run transition. Approval payloads must be bound to the exact canonical action.
- Model output and tool arguments are untrusted. Keep run events and usage telemetry auditable.
- Production remains not ready until all documented release blockers and independent acceptance gates are closed. Never remove blockers merely to make status appear green.

## Verification
Follow the CI workflow: backend Ruff/pytest/migrations, simulation package tests, Compose validation and image builds; frontend typecheck/build. Use isolated test infrastructure. Do not start optional workers unless explicitly required and approved.

## Common operating requirements
- Read the two imported policy documents and relevant architecture, security, release and operational documents before changing code.
- Use one write-capable implementer per file scope. Specialist reviewer agents are read-only.
- Do not weaken root OpenCode or Claude Code permission policies to avoid approval prompts.
- Never grant agents production credentials, broad network egress, arbitrary shell, database-owner access or side-effect tools as routine work.
- Select models from the current provider catalogue by risk tier; do not hard-code model IDs in shared configuration.
- Use current CI and source manifests as the authority for commands. Record exact checks and results.
