"""Add workspace policy rules and approval workflows.
Revision ID: 0004_policy_approvals
Revises: 0003_work_and_governance
"""
import sqlalchemy as sa
from alembic import op

revision = "0004_policy_approvals"
down_revision = "0003_work_and_governance"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    uuid = sa.Uuid(as_uuid=True)
    now = sa.func.now()
    op.create_table(
        "policy_rules",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("created_by", uuid, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action_key", sa.String(120), nullable=False),
        sa.Column("effect", sa.String(24), nullable=False, server_default="require_approval"),
        sa.Column("risk_level", sa.String(16), nullable=False, server_default="medium"),
        sa.Column("required_approvals", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("approver_roles", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
        sa.Column("allow_requester_approval", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("approval_ttl_minutes", sa.Integer(), nullable=False, server_default="60"),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.UniqueConstraint("organisation_id", "workspace_id", "action_key", name="uq_policy_rule_workspace_action"),
        sa.CheckConstraint("effect IN ('require_approval', 'deny')", name="ck_policy_rule_effect"),
        sa.CheckConstraint("risk_level IN ('low', 'medium', 'high', 'critical')", name="ck_policy_rule_risk"),
        sa.CheckConstraint("required_approvals BETWEEN 1 AND 3", name="ck_policy_rule_approvals"),
        sa.CheckConstraint("approval_ttl_minutes BETWEEN 5 AND 10080", name="ck_policy_rule_ttl"),
    )
    op.create_index("ix_policy_rules_workspace_enabled", "policy_rules", ["workspace_id", "enabled"])

    op.create_table(
        "approval_requests",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("policy_rule_id", uuid, sa.ForeignKey("policy_rules.id"), nullable=False),
        sa.Column("requested_by", uuid, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("action_key", sa.String(120), nullable=False),
        sa.Column("resource_type", sa.String(80), nullable=False),
        sa.Column("resource_id", uuid, nullable=True),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("action_payload", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("payload_hash", sa.String(64), nullable=False),
        sa.Column("risk_level", sa.String(16), nullable=False),
        sa.Column("required_approvals", sa.Integer(), nullable=False),
        sa.Column("approver_roles_snapshot", sa.JSON(), nullable=False, server_default=sa.text("'[]'::json")),
        sa.Column("allow_requester_approval_snapshot", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("status IN ('pending', 'approved', 'rejected', 'expired', 'cancelled')", name="ck_approval_request_status"),
        sa.CheckConstraint("risk_level IN ('low', 'medium', 'high', 'critical')", name="ck_approval_request_risk"),
        sa.CheckConstraint("required_approvals BETWEEN 1 AND 3", name="ck_approval_request_count"),
    )
    op.create_index("ix_approval_requests_workspace_status", "approval_requests", ["workspace_id", "status", "created_at"])
    op.create_index("ix_approval_requests_policy", "approval_requests", ["policy_rule_id"])

    op.create_table(
        "approval_decisions",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("approval_request_id", uuid, sa.ForeignKey("approval_requests.id"), nullable=False),
        sa.Column("decided_by", uuid, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("decision", sa.String(16), nullable=False),
        sa.Column("comment", sa.String(2000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.UniqueConstraint("approval_request_id", "decided_by", name="uq_approval_decision_actor"),
        sa.CheckConstraint("decision IN ('approved', 'rejected')", name="ck_approval_decision_value"),
    )
    op.create_index("ix_approval_decisions_request", "approval_decisions", ["approval_request_id", "created_at"])

    for table in ("policy_rules", "approval_requests", "approval_decisions"):
        op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY')
    tenant_predicate = """
        organisation_id = NULLIF(current_setting('app.organisation_id', true), '')::uuid
        AND workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid
    """
    for table in ("policy_rules", "approval_requests"):
        op.execute(f"""
            CREATE POLICY {table}_tenant_scope ON {table}
            FOR ALL USING ({tenant_predicate}) WITH CHECK ({tenant_predicate})
        """)
    op.execute(f"""
        CREATE POLICY approval_decisions_tenant_read ON approval_decisions
        FOR SELECT USING ({tenant_predicate})
    """)
    op.execute(f"""
        CREATE POLICY approval_decisions_tenant_insert ON approval_decisions
        FOR INSERT WITH CHECK ({tenant_predicate})
    """)
    op.execute("GRANT SELECT, INSERT, UPDATE ON policy_rules TO pentagon_app")
    op.execute("GRANT SELECT, INSERT, UPDATE ON approval_requests TO pentagon_app")
    op.execute("GRANT SELECT, INSERT ON approval_decisions TO pentagon_app")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    op.drop_table("approval_decisions")
    op.drop_table("approval_requests")
    op.drop_table("policy_rules")
