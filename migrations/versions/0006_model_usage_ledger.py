"""Add tenant-scoped append-only model usage ledger.

Revision ID: 0006_model_usage_ledger
Revises: 0005_agent_runtime_control
"""
import sqlalchemy as sa
from alembic import op

revision = "0006_model_usage_ledger"
down_revision = "0005_agent_runtime_control"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    uuid = sa.Uuid(as_uuid=True)
    op.create_table(
        "model_usage_events",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("run_id", uuid, sa.ForeignKey("agent_runs.id"), nullable=False),
        sa.Column("agent_id", uuid, sa.ForeignKey("agents.id"), nullable=False),
        sa.Column("provider", sa.String(80), nullable=False),
        sa.Column("model", sa.String(160), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False),
        sa.Column("completion_tokens", sa.Integer(), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=False),
        sa.Column("source", sa.String(40), nullable=False, server_default="worker_reported"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("run_id", name="uq_model_usage_run"),
        sa.CheckConstraint(
            "prompt_tokens >= 0 AND completion_tokens >= 0 AND latency_ms >= 0",
            name="ck_model_usage_nonnegative",
        ),
    )
    op.create_index(
        "ix_model_usage_workspace_created", "model_usage_events", ["workspace_id", "created_at"]
    )
    op.create_index(
        "ix_model_usage_agent_created", "model_usage_events", ["agent_id", "created_at"]
    )
    op.execute("ALTER TABLE model_usage_events ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE model_usage_events FORCE ROW LEVEL SECURITY")
    predicate = """
        organisation_id = NULLIF(current_setting('app.organisation_id', true), '')::uuid
        AND workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid
    """
    op.execute(f"""
        CREATE POLICY model_usage_tenant_read ON model_usage_events
        FOR SELECT USING ({predicate})
    """)
    op.execute(f"""
        CREATE POLICY model_usage_tenant_insert ON model_usage_events
        FOR INSERT WITH CHECK ({predicate})
    """)
    op.execute("GRANT SELECT, INSERT ON model_usage_events TO pentagon_app")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    op.drop_table("model_usage_events")
