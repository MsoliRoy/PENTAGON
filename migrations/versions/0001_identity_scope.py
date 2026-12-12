"""Create identity, organisation and workspace tables.

Revision ID: 0001_identity_scope
Revises:
"""
import sqlalchemy as sa
from alembic import op

revision = "0001_identity_scope"
down_revision = None
branch_labels = None
depends_on = None

uuid_type = sa.Uuid(as_uuid=True)


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")

    op.create_table(
        "users",
        sa.Column("id", uuid_type, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("email", sa.String(length=320), nullable=False),
        sa.Column("display_name", sa.String(length=160), nullable=False),
        sa.Column("password_hash", sa.String(length=512), nullable=False),
        sa.Column("is_platform_admin", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("email", name="uq_users_email"),
    )

    op.create_table(
        "organisations",
        sa.Column("id", uuid_type, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("parent_organisation_id", uuid_type, sa.ForeignKey("organisations.id")),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("legal_name", sa.String(length=200), nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("slug", name="uq_organisations_slug"),
    )

    op.create_table(
        "workspaces",
        sa.Column("id", uuid_type, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid_type, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("name", sa.String(length=160), nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False),
        sa.Column("workspace_type", sa.String(length=32), nullable=False, server_default="general"),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("organisation_id", "slug", name="uq_workspace_org_slug"),
    )
    op.create_index("ix_workspaces_organisation_id", "workspaces", ["organisation_id"])

    op.create_table(
        "organisation_memberships",
        sa.Column("id", uuid_type, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid_type, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("user_id", uuid_type, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("role_key", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("organisation_id", "user_id", name="uq_org_membership_user"),
    )
    op.create_index(
        "ix_organisation_memberships_organisation_id",
        "organisation_memberships",
        ["organisation_id"],
    )
    op.create_index(
        "ix_organisation_memberships_user_id",
        "organisation_memberships",
        ["user_id"],
    )

    op.create_table(
        "workspace_memberships",
        sa.Column("id", uuid_type, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("workspace_id", uuid_type, sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("user_id", uuid_type, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("role_key", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False, server_default="active"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("workspace_id", "user_id", name="uq_workspace_membership_user"),
    )
    op.create_index(
        "ix_workspace_memberships_workspace_id",
        "workspace_memberships",
        ["workspace_id"],
    )
    op.create_index(
        "ix_workspace_memberships_user_id",
        "workspace_memberships",
        ["user_id"],
    )

    if bind.dialect.name == "postgresql":
        for table in (
            "organisations",
            "workspaces",
            "organisation_memberships",
            "workspace_memberships",
        ):
            op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')
            op.execute(f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY')

        op.execute("""
            CREATE POLICY organisation_memberships_self ON organisation_memberships
            FOR SELECT USING (
                user_id = NULLIF(current_setting('app.user_id', true), '')::uuid
            )
        """)
        op.execute("""
            CREATE POLICY workspace_memberships_self ON workspace_memberships
            FOR SELECT USING (
                user_id = NULLIF(current_setting('app.user_id', true), '')::uuid
            )
        """)
        op.execute("""
            CREATE POLICY organisations_member_read ON organisations
            FOR SELECT USING (
                EXISTS (
                    SELECT 1 FROM organisation_memberships m
                    WHERE m.organisation_id = organisations.id
                      AND m.user_id = NULLIF(current_setting('app.user_id', true), '')::uuid
                      AND m.status = 'active'
                )
            )
        """)
        op.execute("""
            CREATE POLICY workspaces_member_read ON workspaces
            FOR SELECT USING (
                EXISTS (
                    SELECT 1 FROM workspace_memberships wm
                    WHERE wm.workspace_id = workspaces.id
                      AND wm.user_id = NULLIF(current_setting('app.user_id', true), '')::uuid
                      AND wm.status = 'active'
                )
                AND EXISTS (
                    SELECT 1 FROM organisation_memberships om
                    WHERE om.organisation_id = workspaces.organisation_id
                      AND om.user_id = NULLIF(current_setting('app.user_id', true), '')::uuid
                      AND om.status = 'active'
                )
            )
        """)


def downgrade() -> None:
    op.drop_table("workspace_memberships")
    op.drop_table("organisation_memberships")
    op.drop_table("workspaces")
    op.drop_table("organisations")
    op.drop_table("users")
