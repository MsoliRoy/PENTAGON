from collections.abc import Iterable

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "platform_admin": frozenset({"*"}),
    "owner": frozenset({
        "organisation.read", "organisation.manage", "workspace.read", "workspace.manage",
        "objective.read", "objective.create", "objective.plan", "objective.cancel",
        "task.read", "task.assign", "agent.read", "agent.manage", "agent.run.request", "agent.run.read", "agent.run.cancel", "agent.run.worker_manage",
        "approval.read", "approval.request", "approval.decide", "approval.cancel", "policy.manage",
        "foresight.scenario.manage", "foresight.run.request", "foresight.run.read",
        "foresight.run.cancel", "foresight.worker.manage", "foresight.run.reconcile",
        "memory.read", "memory.write", "integration.manage", "audit.read",
        "engineering.metrics.read",
    }),
    "admin": frozenset({
        "organisation.read", "workspace.read", "workspace.manage",
        "objective.read", "objective.create", "objective.plan", "objective.cancel",
        "task.read", "task.assign", "agent.read", "agent.run.request", "agent.run.read", "agent.run.cancel",
        "approval.read", "approval.request", "approval.decide", "approval.cancel",
        "foresight.scenario.manage", "foresight.run.request", "foresight.run.read",
        "foresight.run.cancel", "foresight.worker.manage",
        "memory.read", "memory.write", "audit.read",
        "engineering.metrics.read",
    }),
    "member": frozenset({
        "organisation.read", "workspace.read", "objective.read", "objective.create",
        "task.read", "agent.read", "agent.run.request", "agent.run.read", "agent.run.cancel",
        "foresight.run.request", "foresight.run.read", "foresight.run.cancel",
        "approval.read", "approval.request", "approval.cancel", "memory.read",
    }),
    "viewer": frozenset({
        "organisation.read", "workspace.read", "objective.read", "task.read",
        "agent.read", "foresight.run.read", "approval.read", "audit.read",
    }),
}


def permissions_for_roles(roles: Iterable[str]) -> frozenset[str]:
    permissions: set[str] = set()
    for role in roles:
        permissions.update(ROLE_PERMISSIONS.get(role, frozenset()))
    return frozenset(permissions)


def has_permission(permissions: frozenset[str], required: str) -> bool:
    if "*" in permissions or required in permissions:
        return True
    namespace = required.split(".", maxsplit=1)[0]
    return f"{namespace}.*" in permissions
