"""Add workspace monthly token budgets and run reservations.

Revision ID: 0012_workspace_budgets
Revises: 0011_recovery_sessions
"""
import sqlalchemy as sa
from alembic import op

revision = "0012_workspace_budgets"
down_revision = "0011_recovery_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    uuid = sa.Uuid(as_uuid=True)
    op.create_table(
        "workspace_token_budgets",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("monthly_limit_tokens", sa.Integer(), nullable=False, server_default="1000000"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("organisation_id", "workspace_id", name="uq_workspace_token_budget_scope"),
        sa.CheckConstraint("monthly_limit_tokens BETWEEN 10000 AND 1000000000", name="ck_workspace_token_budget_limit"),
    )
    op.create_table(
        "workspace_token_budget_periods",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("monthly_limit_tokens", sa.Integer(), nullable=False),
        sa.Column("reserved_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("consumed_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("organisation_id", "workspace_id", "period_start", name="uq_workspace_token_budget_period"),
        sa.CheckConstraint("monthly_limit_tokens >= 0 AND reserved_tokens >= 0 AND consumed_tokens >= 0", name="ck_workspace_token_budget_period_nonnegative"),
    )
    op.create_index("ix_workspace_token_budget_period_scope", "workspace_token_budget_periods", ["workspace_id", "period_start"])
    op.create_table(
        "run_token_reservations",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False),
        sa.Column("run_id", uuid, sa.ForeignKey("agent_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("period_id", uuid, sa.ForeignKey("workspace_token_budget_periods.id", ondelete="CASCADE"), nullable=False),
        sa.Column("reserved_tokens", sa.Integer(), nullable=False),
        sa.Column("per_attempt_tokens", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="reserved"),
        sa.Column("settled_tokens", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("settled_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("run_id", name="uq_run_token_reservation_run"),
        sa.CheckConstraint("reserved_tokens >= 0 AND per_attempt_tokens >= 0", name="ck_run_token_reservation_nonnegative"),
        sa.CheckConstraint("status IN ('reserved', 'settled', 'released')", name="ck_run_token_reservation_status"),
    )
    op.create_index("ix_run_token_reservation_period", "run_token_reservations", ["period_id", "status"])
    if op.get_bind().dialect.name == "postgresql":
        for table in ("workspace_token_budgets", "workspace_token_budget_periods", "run_token_reservations"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY")
            op.execute(f"""
                CREATE POLICY {table}_tenant_scope ON {table}
                FOR ALL
                USING (
                    organisation_id = NULLIF(current_setting('app.organisation_id', true), '')::uuid
                    AND workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid
                )
                WITH CHECK (
                    organisation_id = NULLIF(current_setting('app.organisation_id', true), '')::uuid
                    AND workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid
                )
            """)
            op.execute(f"GRANT SELECT, INSERT, UPDATE ON {table} TO pentagon_app")


def downgrade() -> None:
    op.drop_index("ix_run_token_reservation_period", table_name="run_token_reservations")
    op.drop_table("run_token_reservations")
    op.drop_index("ix_workspace_token_budget_period_scope", table_name="workspace_token_budget_periods")
    op.drop_table("workspace_token_budget_periods")
    op.drop_table("workspace_token_budgets")
