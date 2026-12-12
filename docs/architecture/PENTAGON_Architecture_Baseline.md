# PENTAGON Architecture Baseline

**Version:** 1.0  
**Status:** Approved  
**Organisation:** Roy AI Group  
**Architecture:** Personal Executive Intelligence + Group-Wide AI Headquarters

## 1. Product mandate

PENTAGON is the central intelligence, orchestration and execution-control platform for Roy AI Group. It coordinates work across people, specialist agents, applications and companies. It does not replace the operational systems it connects.

## 2. Two operating environments

### Personal Executive Intelligence
A private executive workspace for research, communications, planning, decision support, private knowledge and personal workflows.

### Group Intelligence Headquarters
An institutional environment for company operations, specialist agents, group-level intelligence, project coordination, engineering coordination and governance.

These environments share platform infrastructure but retain distinct organisation identities, memberships, permissions, knowledge domains and audit boundaries.

## 3. Platform layers

1. **Experience and command:** unified command centre, workspace selection, agent monitoring, approvals and reporting.
2. **Intelligence orchestration:** objective interpretation, planning, task decomposition, dependency management, routing, result aggregation and escalation.
3. **Agent workforce:** registered specialist capabilities with versions, explicit tool grants, scope, execution limits and evaluation criteria.
4. **Knowledge and memory:** personal, organisational, company, project and agent operational memory with provenance and access control.
5. **Integration and execution:** OXCART, EVA, GitHub, email, calendar, model providers, Ollama and approved external APIs.
6. **Governance and infrastructure:** identity, policy evaluation, approvals, audit, secrets, observability, resource management and deployment control.

## 4. Approved operating principles

- Hybrid deployment: local development and lightweight inference with cloud services where required.
- Progressive autonomy: agents observe, recommend and prepare; routine pre-authorised work may execute; consequential actions require explicit approval.
- Central governance with distributed execution.
- Provider-neutral model gateway.
- Modular monolith first; split services only when scale or isolation requirements justify it.
- Server-verified organisation and workspace context.
- Deny-by-default access control.
- No agent may grant itself permissions or bypass policy enforcement.
- Model output and retrieved content are untrusted input.
- Execution must be verified and auditable; an agent response is not proof of success.

## 5. System boundaries

| System | Responsibility |
|---|---|
| PENTAGON | Objectives, orchestration, agent coordination, governance and executive oversight |
| OXCART | Software engineering, infrastructure and delivery execution |
| EVA | Wealth management and family-office operational data |
| Roy AI Group | Group identity, corporate hierarchy and venture coordination |

PENTAGON integrations must use authenticated APIs and scoped service identities. EVA client and portfolio data remains governed by EVA's own security and regulatory controls.

## 6. Initial implementation stack

- Python, FastAPI, Pydantic and SQLAlchemy.
- PostgreSQL with Alembic migrations.
- Redis only when asynchronous workloads require it.
- Next.js and TypeScript for the command interface.
- Docker and GitHub Actions.
- Ollama and external model providers behind a provider-neutral gateway.

## 7. Initial delivery sequence

1. Identity, organisation and workspace foundations.
2. Verified active context and tenant isolation.
3. Objective and task orchestration.
4. Agent registry and bounded runtime.
5. Policy, approvals and audit.
6. Institutional memory.
7. Executive command interface.
8. OXCART and EVA integrations.
9. Progressive autonomous workflows.

## 8. Release boundaries

The first foundation release is not an autonomous agent platform and is not production-ready merely because the API starts. Acceptance requires automated tests, PostgreSQL RLS verification, secret management, backup/restore testing, deployment controls and documented operational procedures.

See [the engineering master specification](PENTAGON_Engineering_Master_Specification.md), [the implementation pack](PENTAGON_Engineering_Implementation_Pack_v1.md), and [the phase-one repository audit](../engineering/IMPLEMENTATION_AUDIT.md).
