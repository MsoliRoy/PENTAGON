from collections.abc import Iterable

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "platform_admin": frozenset({"*"}),
    "owner": frozenset(
        {
            "organisation.read",
            "organisation.manage",
            "workspace.read",
            "workspace.manage",
            "objective.read",
            "objective.create",
            "objective.plan",
            "objective.cancel",
            "task.read",
            "task.assign",
            "agent.read",
            "agent.manage",
            "approval.read",
            "approval.decide",
            "memory.read",
            "memory.write",
            "integration.manage",
            "audit.read",
        }
    ),
    "admin": frozenset(
        {
            "organisation.read",
            "workspace.read",
            "workspace.manage",
            "objective.read",
            "objective.create",
            "objective.plan",
            "objective.cancel",
            "task.read",
            "task.assign",
            "agent.read",
            "approval.read",
            "approval.decide",
            "memory.read",
            "memory.write",
            "audit.read",
        }
    ),
    "member": frozenset(
        {
            "organisation.read",
            "workspace.read",
            "objective.read",
            "objective.create",
            "task.read",
            "agent.read",
            "approval.read",
            "memory.read",
        }
    ),
    "viewer": frozenset(
        {
            "organisation.read",
            "workspace.read",
            "objective.read",
            "task.read",
            "agent.read",
            "approval.read",
            "audit.read",
        }
    ),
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
