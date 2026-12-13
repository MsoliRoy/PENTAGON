"""Add workspace-scoped integration planning registry.

Revision ID: 0013_integration_registry
Revises: 0012_workspace_budgets
"""

import sqlalchemy as sa
from alembic import op

revision = "0013_integration_registry"
down_revision = "0012_workspace_budgets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    uuid_type = sa.Uuid(as_uuid=True)
    op.create_table(
        "integration_connections",
        sa.Column("id", uuid_type, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column(
            "organisation_id",
            uuid_type,
            sa.ForeignKey("organisations.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "workspace_id",
            uuid_type,
            sa.ForeignKey("workspaces.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("system_key", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="planned"),
        sa.Column("created_by", uuid_type, sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint(
            "organisation_id",
            "workspace_id",
            "system_key",
            name="uq_integration_connection_workspace_system",
        ),
        sa.CheckConstraint(
            "system_key IN ('oxcart', 'github', 'roy_ai', 'eva', 'orbit', "
            "'hanawi', 'ai_hedge_fund', 'trading', 'ussd', 'cloud')",
            name="ck_integration_connection_system_key",
        ),
        sa.CheckConstraint(
            "status IN ('planned', 'suspended')",
            name="ck_integration_connection_status",
        ),
    )
    op.create_index(
        "ix_integration_connections_workspace",
        "integration_connections",
        ["workspace_id", "created_at"],
    )

    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE integration_connections ENABLE ROW LEVEL SECURITY")
        op.execute("ALTER TABLE integration_connections FORCE ROW LEVEL SECURITY")
        op.execute("""
            CREATE POLICY integration_connections_tenant_read
            ON integration_connections
            FOR SELECT
            USING (
                organisation_id = NULLIF(current_setting('app.organisation_id', true), '')::uuid
                AND workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid
            )
        """)
        op.execute("""
            CREATE POLICY integration_connections_tenant_insert
            ON integration_connections
            FOR INSERT
            WITH CHECK (
                organisation_id = NULLIF(current_setting('app.organisation_id', true), '')::uuid
                AND workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid
            )
        """)
        op.execute("GRANT SELECT, INSERT ON integration_connections TO pentagon_app")


def downgrade() -> None:
    op.drop_index("ix_integration_connections_workspace", table_name="integration_connections")
    op.drop_table("integration_connections")
