from collections.abc import Iterable

# Permissions that describe authority over the organisation itself. They are only
# granted by the organisation membership role and never by a workspace role.
ORGANISATION_SCOPED_PERMISSIONS: frozenset[str] = frozenset({
    "organisation.read",
    "organisation.manage",
})

# Permissions that describe authority inside a single workspace. They are only
# granted by the workspace membership role. Organisation roles that happen to
# mention them (for example "owner") do not grant them without a workspace grant.
WORKSPACE_SCOPED_PERMISSIONS: frozenset[str] = frozenset({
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
    "agent.run.request",
    "agent.run.read",
    "engineering.metrics.read",
    "agent.run.cancel",
    "agent.run.worker_manage",
    "approval.read",
    "approval.request",
    "approval.decide",
    "approval.cancel",
    "policy.manage",
    "foresight.scenario.manage",
    "foresight.run.request",
    "foresight.run.read",
    "foresight.run.cancel",
    "foresight.worker.manage",
    "foresight.run.reconcile",
    "integration.read",
    "integration.manage",
    "integration.github.read",
    "integration.oxcart.read",
    "audit.read",
})

PLATFORM_ADMIN_PERMISSIONS: frozenset[str] = frozenset({"*"})

ROLE_PERMISSIONS: dict[str, frozenset[str]] = {
    "platform_admin": PLATFORM_ADMIN_PERMISSIONS,
    "owner": frozenset({
        "organisation.read", "organisation.manage", "workspace.read", "workspace.manage",
        "objective.read", "objective.create", "objective.plan", "objective.cancel",
        "task.read", "task.assign", "agent.read", "agent.manage", "agent.run.request", "agent.run.read", "agent.run.cancel", "agent.run.worker_manage",
        "approval.read", "approval.request", "approval.decide", "approval.cancel", "policy.manage",
        "foresight.scenario.manage", "foresight.run.request", "foresight.run.read",
        "foresight.run.cancel", "foresight.worker.manage", "foresight.run.reconcile",
        "integration.read", "integration.manage", "integration.github.read",
        "integration.oxcart.read", "audit.read", "engineering.metrics.read",
    }),
    "admin": frozenset({
        "organisation.read", "workspace.read", "workspace.manage",
        "objective.read", "objective.create", "objective.plan", "objective.cancel",
        "task.read", "task.assign", "agent.read", "agent.run.request", "agent.run.read", "agent.run.cancel",
        "approval.read", "approval.request", "approval.decide", "approval.cancel",
        "foresight.scenario.manage", "foresight.run.request", "foresight.run.read",
        "foresight.run.cancel", "foresight.worker.manage",
        "integration.read", "integration.manage", "integration.github.read",
        "integration.oxcart.read", "audit.read", "engineering.metrics.read",
    }),
    "member": frozenset({
        "organisation.read", "workspace.read", "objective.read", "objective.create",
        "task.read", "agent.read", "agent.run.request", "agent.run.read", "agent.run.cancel",
        "foresight.run.request", "foresight.run.read", "foresight.run.cancel",
        "approval.read", "approval.request", "approval.cancel", "integration.read",
        "audit.read",
    }),
    "viewer": frozenset({
        "organisation.read", "workspace.read", "objective.read", "task.read",
        "agent.read", "foresight.run.read", "approval.read", "integration.read", "audit.read",
    }),
}


def permissions_for_scope(
    organisation_role: str,
    workspace_role: str,
) -> frozenset[str]:
    """Return effective permissions without crossing organisation/workspace scopes.

    Authorisation is deny-by-default: an unknown or missing role contributes no
    permissions. Organisation-level authority is granted only by the organisation
    role, and workspace-level authority only by the workspace role. The two sets
    are combined with a union of *disjoint scopes*, never a union of role
    permissions, so a workspace viewer can never inherit an organisation member's
    workspace write permissions (or vice versa).
    """
    organisation_permissions = (
        ROLE_PERMISSIONS.get(organisation_role, frozenset())
        & ORGANISATION_SCOPED_PERMISSIONS
    )
    workspace_permissions = (
        ROLE_PERMISSIONS.get(workspace_role, frozenset())
        & WORKSPACE_SCOPED_PERMISSIONS
    )
    return frozenset(organisation_permissions | workspace_permissions)


def permissions_for_roles(roles: Iterable[str]) -> frozenset[str]:
    """Legacy single-scope helper retained for explicit role introspection.

    Callers evaluating a request must use :func:`permissions_for_scope` so that
    organisation and workspace grants cannot be combined accidentally.
    """
    permissions: set[str] = set()
    for role in roles:
        permissions.update(ROLE_PERMISSIONS.get(role, frozenset()))
    return frozenset(permissions)


def has_permission(permissions: frozenset[str], required: str) -> bool:
    if "*" in permissions or required in permissions:
        return True
    namespace = required.split(".", maxsplit=1)[0]
    return f"{namespace}.*" in permissions
