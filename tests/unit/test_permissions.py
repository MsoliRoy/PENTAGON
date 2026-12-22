from pentagon.identity.permissions import has_permission, permissions_for_roles


def test_owner_combines_expected_permissions() -> None:
    permissions = permissions_for_roles(["owner"])
    assert "organisation.manage" in permissions
    assert "workspace.manage" in permissions
    assert "approval.decide" in permissions
    assert has_permission(permissions, "engineering.metrics.read")


def test_admin_can_read_engineering_metrics() -> None:
    permissions = permissions_for_roles(["admin"])
    assert has_permission(permissions, "engineering.metrics.read")


def test_member_and_viewer_cannot_read_engineering_metrics() -> None:
    member_permissions = permissions_for_roles(["member"])
    viewer_permissions = permissions_for_roles(["viewer"])
    assert not has_permission(member_permissions, "engineering.metrics.read")
    assert not has_permission(viewer_permissions, "engineering.metrics.read")
    # The new reporting permission is narrower than agent execution visibility.
    assert has_permission(member_permissions, "agent.run.read")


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
    assert has_permission(permissions, "engineering.metrics.read")
