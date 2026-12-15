# RBAC scope model

## Decision

Authorisation is evaluated per **scope**, not by unioning the permissions of every
role a principal holds.

- **Organisation scope** grants authority over the organisation itself
  (`organisation.read`, `organisation.manage`). It is derived only from the
  organisation membership role.
- **Workspace scope** grants authority inside one workspace (objectives, tasks,
  agents, runs, approvals, policies, foresight, memory, integrations, audit). It
  is derived only from the workspace membership role.

The effective permission set is the union of the two *disjoint scopes*:

```
effective = (organisation_role ∩ ORGANISATION_SCOPED_PERMISSIONS)
          ∪ (workspace_role     ∩ WORKSPACE_SCOPED_PERMISSIONS)
```

Unknown or missing roles contribute nothing. Platform administrators are the only
principals that receive the explicit `*` wildcard, and only through
`User.is_platform_admin`.

Implementation: `pentagon/identity/permissions.py`
(`permissions_for_scope`) and `pentagon/identity/dependencies.py`
(`resolve_request_context`).

## Why

The previous implementation built a single role set from the organisation role and
the workspace role, then unioned the permissions of each role:

```python
roles = {org_membership.role_key, workspace_membership.role_key}
permissions = permissions_for_roles(roles)
```

That let an organisation `member` combined with a workspace `viewer` inherit the
member role's workspace write permissions, including `objective.create`
(the D-02 finding). A workspace viewer could create objectives even though the
workspace role was read-only.

Scope-aware resolution makes the workspace role authoritative for workspace
actions and the organisation role authoritative for organisation actions. A
principal never gains a permission from a role that was not granted in the scope
where the permission applies.

## Examples

| Organisation role | Workspace role | `objective.create` | `organisation.manage` |
|---|---|---|---|
| `member` | `viewer` | no | no |
| `member` | `owner` | yes | no |
| `owner` | `viewer` | no | yes |
| `viewer` | `owner` | yes | no |
| `owner` | `owner` | yes | yes |
| unknown | `viewer` | no | no |
| `member` | unknown | no | no |

Cross-tenant isolation is unchanged: a workspace must belong to the organisation
in the request headers and the principal must hold active memberships in both.

## Test coverage

- `tests/unit/test_permissions.py` — scope partition, deny-by-default, role and
  workspace authority cannot cross scopes, exact `member`+`viewer` and
  `owner`+`viewer` sets.
- `tests/integration/test_postgres_rbac_scope.py` — real PostgreSQL and HTTP:
  all eight mixed-role combinations, `POST /objectives` allow/deny, read access
  retained, cross-tenant and mismatched-header rejection, explicit platform-admin
  wildcard.
