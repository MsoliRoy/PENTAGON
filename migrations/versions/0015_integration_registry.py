"""Add workspace-scoped integration records.

Revision ID: 0015_integration_registry
Revises: 0014_audit_correlation
"""

import sqlalchemy as sa
from alembic import op

revision = "0015_integration_registry"
down_revision = "0014_audit_correlation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    uuid = sa.Uuid(as_uuid=True)
    now = sa.func.now()

    op.create_table(
        "integration_records",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("created_by", uuid, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("provider_key", sa.String(80), nullable=False),
        sa.Column("category", sa.String(32), nullable=False, server_default="other"),
        sa.Column("service_identity", sa.String(160), nullable=True),
        sa.Column("secret_reference", sa.String(240), nullable=True),
        sa.Column("notes", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(16), nullable=False, server_default="draft"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.UniqueConstraint(
            "organisation_id",
            "workspace_id",
            "provider_key",
            name="uq_integration_workspace_provider",
        ),
        sa.CheckConstraint(
            "category IN ('engineering', 'family_office', 'source_control', "
            "'model_provider', 'other')",
            name="ck_integration_category",
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'active', 'disabled')",
            name="ck_integration_status",
        ),
    )
    op.create_index(
        "ix_integration_records_workspace_status",
        "integration_records",
        ["workspace_id", "status"],
    )
    op.execute("ALTER TABLE integration_records ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE integration_records FORCE ROW LEVEL SECURITY")
    op.execute(
        """
        CREATE POLICY integration_records_tenant_scope ON integration_records
        FOR ALL
        USING (
            organisation_id = NULLIF(current_setting('app.organisation_id', true), '')::uuid
            AND workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid
        )
        WITH CHECK (
            organisation_id = NULLIF(current_setting('app.organisation_id', true), '')::uuid
            AND workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid
        )
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON integration_records TO pentagon_app")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    op.drop_index("ix_integration_records_workspace_status", table_name="integration_records")
    op.drop_table("integration_records")
