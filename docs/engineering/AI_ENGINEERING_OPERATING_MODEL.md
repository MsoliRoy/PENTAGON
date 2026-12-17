# AI Engineering Operating Model

**Policy ID:** ROY-ENG-OPS-1.0

## 1. Roles
| Role | Responsibility | Boundary |
|---|---|---|
| General / Engineering Lead | Intake, decomposition, model routing, owners, sequencing, budget and evidence | Coordinates; cannot self-approve privileged actions or releases |
| Architect | Boundaries, ADRs, interfaces, migration/rollback plan | Read-only |
| Implementer | Assigned code/config change | One writer per scope |
| Security Reviewer | Identity/access, tenancy, secrets, supply chain, abuse cases | Read-only |
| Database Reviewer | Schema, migrations, RLS, constraints, transactions, roles | Read-only |
| Code Reviewer | Correctness, regressions, maintainability, performance, tests | Read-only and independent |
| QA / Release Owner | Test evidence, CI, release gates, rollback | Cannot waive failed controls |
| Human owner | Consequential decisions and protected operations | Final approval authority |

OpenCode defaults to General as the primary agent. Claude Code uses its main session as lead and project specialists for bounded reviews. Agent names do not confer permissions in the application.

## 2. Delivery sequence
1. Intake: define outcome, owner, repo, branch, data class and consequence tier.
2. Discover: inspect repo status, instructions, ADRs, CI, tests and source of truth.
3. Plan: map affected components, options, acceptance criteria, risks, dependencies, migration and rollback.
4. Implement: isolated branch/worktree; one writer per scope.
5. Verify: run relevant checks and capture exact commands/results.
6. Review independently: Security for security-sensitive work, Database for data/schema work, Code for material changes. High-impact changes require a separate model/provider where available.
7. Remediate: resolve findings and rerun affected checks.
8. Release: human approval for protected operations; preserve evidence and limitations.

Mechanical/documentation-only changes may use a shorter flow but still need diff review and an accurate status report.

## 3. Model routing by risk
| Tier | Work | Model class | Review |
|---|---|---|---|
| T0 | Formatting, narrow docs, repetitive edits | Fast/economical | Diff + targeted check |
| T1 | Isolated features, ordinary fixes/refactors | Strong coding model | Independent code review for material changes |
| T2 | Architecture, authentication, tenancy, financial logic, migrations, production security | Highest-reasoning available | Separate-context independent review; different provider/model where practical |
| T3 | Production data/deploy, destructive changes, money/legal/external side effects | Model prepares only; model does not confer authority | Explicit human decision and deterministic controls |

OpenCode: select from the installed provider catalogue; do not pin model IDs in shared config without measured need. Claude Code: use current Haiku for bounded reconnaissance/mechanical work, Sonnet for most implementation/review, and Opus for complex/high-impact reasoning where available. Verify actual model and effort. Different agents on the same model/context are not independent assurance.

## 4. Cost and context controls
- Set task ceiling: model tier, parallel agents, retry cap and deliverable. Ask before exceeding it.
- Use only subagents that reduce context load or provide independent expertise.
- Keep prompts narrow: repo, exact scope, output, allowed tools and stop conditions.
- Prefer diffs/file ranges over repeated full-repository or full-log context.
- After two materially similar failed attempts, stop and diagnose rather than repeating.
- Capture provider/model, tier, usage/cost when available, retries and review outcome. Subscription quota is not audited USD cost; never invent spend data.
- Track cost per accepted change, first-pass CI, escaped defects, rework and review yield. Do not sacrifice quality for token savings.

## 5. Reviewer output
Return verdict (approve / approve with notes / changes required), evidence-backed findings with severity, exact file/line, scenario, consequence and correction, coverage and limitations. No evidence, no finding. No approval with unresolved Critical/High findings. Reviewers do not edit.

## 6. Parallelism and trust
Parallelise research/review when independent. Give every writer a distinct branch/worktree and file ownership. General integrates results. Review agents are read-only. Do not give agents production credentials, unrestricted egress, Docker socket, unrestricted browser or financial/identity side-effect tools. Validate tool arguments and bind approvals to the exact action/target.

## 7. Configuration checks
OpenCode: /status, /agents, /models; verify General, instructions and permission prompts. Claude Code: /status, /agents, /context all; verify imported AGENTS.md, settings and subagents; use claude doctor for errors. Validate JSON/JSONC and check current official docs after product updates.

## 8. Task brief
Outcome and acceptance criteria; repo/base branch/worktree; scope/exclusions; risk/data class; model and spend/retry ceiling; implementer/reviewer; checks; migration/rollback; human release approvals.
