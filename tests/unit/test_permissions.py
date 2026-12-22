from pentagon.identity.permissions import (
    ORGANISATION_SCOPED_PERMISSIONS,
    ROLE_PERMISSIONS,
    WORKSPACE_SCOPED_PERMISSIONS,
    has_permission,
    permissions_for_roles,
    permissions_for_scope,
)


def test_owner_combines_expected_permissions() -> None:
    permissions = permissions_for_roles(["owner"])
    assert "organisation.manage" in permissions
    assert "workspace.manage" in permissions
    assert "approval.decide" in permissions


def test_unknown_role_fails_closed() -> None:
    permissions = permissions_for_roles(["unexpected-role"])
    assert permissions == frozenset()
    assert not has_permission(permissions, "objective.create")


def test_viewer_cannot_manage_agents_or_approve_actions() -> None:
    permissions = permissions_for_roles(["viewer"])
    assert has_permission(permissions, "objective.read")
    assert not has_permission(permissions, "agent.manage")
    assert not has_permission(permissions, "approval.decide")


def test_platform_admin_wildcard_is_explicit() -> None:
    permissions = permissions_for_roles(["platform_admin"])
    assert has_permission(permissions, "policy.manage")


def test_every_role_permission_has_exactly_one_authorisation_scope() -> None:
    """Guard against adding a permission that is never granted or double-granted."""
    assert not (ORGANISATION_SCOPED_PERMISSIONS & WORKSPACE_SCOPED_PERMISSIONS)
    unclassified = (
        set().union(*ROLE_PERMISSIONS.values())
        - ORGANISATION_SCOPED_PERMISSIONS
        - WORKSPACE_SCOPED_PERMISSIONS
        - {"*"}
    )
    assert unclassified == set()


def test_unimplemented_memory_permissions_are_not_granted() -> None:
    """D-11: do not advertise permissions for a memory subsystem that is not delivered."""
    all_permissions = set().union(*ROLE_PERMISSIONS.values())
    assert not {permission for permission in all_permissions if permission.startswith("memory.")}


def test_integration_read_is_available_to_workspace_roles_and_write_is_restricted() -> None:
    assert has_permission(permissions_for_scope("owner", "viewer"), "integration.read")
    assert not has_permission(permissions_for_scope("owner", "viewer"), "integration.manage")
    assert not has_permission(permissions_for_scope("owner", "member"), "integration.manage")
    assert has_permission(permissions_for_scope("owner", "owner"), "integration.manage")
    assert has_permission(permissions_for_scope("owner", "admin"), "integration.manage")


def test_member_with_workspace_viewer_cannot_create_objectives() -> None:
    """D-02 regression: organisation member must not inherit viewer write access."""
    permissions = permissions_for_scope("member", "viewer")
    assert "objective.create" not in permissions
    assert "agent.manage" not in permissions
    assert "task.assign" not in permissions
    assert "approval.decide" not in permissions
    assert "policy.manage" not in permissions
    assert has_permission(permissions, "objective.read")
    assert has_permission(permissions, "organisation.read")


def test_workspace_role_is_authoritative_for_workspace_permissions() -> None:
    """An organisation owner with a viewer workspace grant is still a viewer."""
    permissions = permissions_for_scope("owner", "viewer")
    assert "organisation.manage" in permissions
    assert "objective.create" not in permissions
    assert "workspace.manage" not in permissions
    assert "approval.decide" not in permissions
    assert has_permission(permissions, "objective.read")


def test_organisation_role_cannot_grant_workspace_authority() -> None:
    """No organisation role can manufacture a workspace write grant."""
    for organisation_role in ROLE_PERMISSIONS:
        permissions = permissions_for_scope(organisation_role, "viewer")
        workspace_permissions = permissions & WORKSPACE_SCOPED_PERMISSIONS
        assert workspace_permissions == (
            ROLE_PERMISSIONS["viewer"] & WORKSPACE_SCOPED_PERMISSIONS
        ), organisation_role
        assert "objective.create" not in permissions, organisation_role


def test_workspace_role_cannot_grant_organisation_authority() -> None:
    """No workspace role can manufacture organisation-level authority."""
    for workspace_role in ROLE_PERMISSIONS:
        permissions = permissions_for_scope("viewer", workspace_role)
        organisation_permissions = permissions & ORGANISATION_SCOPED_PERMISSIONS
        assert organisation_permissions == (
            ROLE_PERMISSIONS["viewer"] & ORGANISATION_SCOPED_PERMISSIONS
        ), workspace_role
        assert "organisation.manage" not in permissions, workspace_role


def test_workspace_owner_can_create_objectives_without_organisation_authority() -> None:
    permissions = permissions_for_scope("viewer", "owner")
    assert has_permission(permissions, "objective.create")
    assert "organisation.manage" not in permissions


def test_unknown_roles_fail_closed_in_scoped_resolution() -> None:
    assert permissions_for_scope("unexpected-role", "viewer") == (
        ROLE_PERMISSIONS["viewer"] & WORKSPACE_SCOPED_PERMISSIONS
    )
    assert permissions_for_scope("owner", "unexpected-role") == (
        ROLE_PERMISSIONS["owner"] & ORGANISATION_SCOPED_PERMISSIONS
    )
    assert permissions_for_scope("unexpected-role", "unexpected-role") == frozenset()


def test_private_provider_evidence_requires_workspace_owner_or_admin() -> None:
    for workspace_role in ("owner", "admin"):
        permissions = permissions_for_scope("member", workspace_role)
        assert has_permission(permissions, "integration.github.read")
        assert has_permission(permissions, "integration.oxcart.read")

    for workspace_role in ("member", "viewer"):
        permissions = permissions_for_scope("owner", workspace_role)
        assert not has_permission(permissions, "integration.github.read")
        assert not has_permission(permissions, "integration.oxcart.read")


def test_generic_registry_read_does_not_grant_provider_evidence() -> None:
    permissions = permissions_for_scope("owner", "viewer")
    assert has_permission(permissions, "integration.read")
    assert not has_permission(permissions, "integration.github.read")
    assert not has_permission(permissions, "integration.oxcart.read")


def test_member_can_read_audit_events() -> None:
    permissions = permissions_for_scope("member", "member")
    assert has_permission(permissions, "audit.read")


def test_member_has_same_audit_read_as_viewer() -> None:
    member = permissions_for_scope("member", "member")
    viewer = permissions_for_scope("viewer", "viewer")
    assert has_permission(member, "audit.read")
    assert has_permission(viewer, "audit.read")


def test_engineering_metrics_read_is_restricted_to_workspace_owners_and_admins() -> None:
    assert has_permission(
        permissions_for_scope("member", "owner"), "engineering.metrics.read"
    )
    assert has_permission(
        permissions_for_scope("member", "admin"), "engineering.metrics.read"
    )
    assert not has_permission(
        permissions_for_scope("owner", "viewer"), "engineering.metrics.read"
    )
    assert not has_permission(
        permissions_for_scope("owner", "member"), "engineering.metrics.read"
    )


def test_engineering_metrics_permission_is_workspace_scoped() -> None:
    assert "engineering.metrics.read" in WORKSPACE_SCOPED_PERMISSIONS
    assert "engineering.metrics.read" not in ORGANISATION_SCOPED_PERMISSIONS
