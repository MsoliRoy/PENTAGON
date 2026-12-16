from pentagon.identity.permissions import has_permission, permissions_for_roles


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


def test_private_provider_evidence_is_restricted_to_owner_and_admin() -> None:
    for role in ("owner", "admin"):
        permissions = permissions_for_roles([role])
        assert has_permission(permissions, "integration.github.read")
        assert has_permission(permissions, "integration.oxcart.read")

    for role in ("member", "viewer"):
        permissions = permissions_for_roles([role])
        assert not has_permission(permissions, "integration.github.read")
        assert not has_permission(permissions, "integration.oxcart.read")


def test_generic_integration_catalogue_access_does_not_grant_provider_data_access() -> None:
    viewer = permissions_for_roles(["viewer"])
    assert has_permission(viewer, "integration.read")
    assert not has_permission(viewer, "integration.github.read")
    assert not has_permission(viewer, "integration.oxcart.read")
