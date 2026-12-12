"""Add tenant-scoped objectives, tasks, agent registry and append-only audit.

Revision ID: 0003_work_and_governance
Revises: 0002_users_rls_auth
"""
import sqlalchemy as sa
from alembic import op

revision = "0003_work_and_governance"
down_revision = "0002_users_rls_auth"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    uuid = sa.Uuid(as_uuid=True)
    now = sa.func.now()
    json_default = sa.text("'[]'::json")
    op.create_table(
        "objectives",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("created_by", uuid, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="draft"),
        sa.Column("priority", sa.String(16), nullable=False, server_default="normal"),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.CheckConstraint(
            "status IN ('draft', 'active', 'on_hold', 'completed', 'cancelled')",
            name="ck_objective_status",
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'normal', 'high', 'critical')",
            name="ck_objective_priority",
        ),
    )
    op.create_index(
        "ix_objectives_workspace_created", "objectives", ["workspace_id", "created_at"]
    )

    op.create_table(
        "agents",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("created_by", uuid, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("agent_key", sa.String(80), nullable=False),
        sa.Column("name", sa.String(160), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("version", sa.String(40), nullable=False, server_default="0.1.0"),
        sa.Column("status", sa.String(24), nullable=False, server_default="draft"),
        sa.Column("execution_mode", sa.String(24), nullable=False, server_default="advisory"),
        sa.Column("capabilities", sa.JSON(), nullable=False, server_default=json_default),
        sa.Column("requested_tools", sa.JSON(), nullable=False, server_default=json_default),
        sa.Column("tool_grants", sa.JSON(), nullable=False, server_default=json_default),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.UniqueConstraint(
            "organisation_id", "workspace_id", "agent_key", name="uq_agent_key_per_workspace"
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'active', 'paused', 'retired')",
            name="ck_agent_status",
        ),
        sa.CheckConstraint("execution_mode = 'advisory'", name="ck_agent_advisory_only"),
    )
    op.create_index("ix_agents_workspace_status", "agents", ["workspace_id", "status"])

    op.create_table(
        "tasks",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("objective_id", uuid, sa.ForeignKey("objectives.id"), nullable=False),
        sa.Column("created_by", uuid, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("assigned_user_id", uuid, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("assigned_agent_id", uuid, sa.ForeignKey("agents.id"), nullable=True),
        sa.Column("title", sa.String(240), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(24), nullable=False, server_default="planned"),
        sa.Column("priority", sa.String(16), nullable=False, server_default="normal"),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("dependencies", sa.JSON(), nullable=False, server_default=json_default),
        sa.Column("due_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.CheckConstraint(
            "status IN ('planned', 'queued', 'in_progress', 'blocked', 'completed', 'cancelled')",
            name="ck_task_status",
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'normal', 'high', 'critical')",
            name="ck_task_priority",
        ),
        sa.CheckConstraint(
            "NOT (assigned_user_id IS NOT NULL AND assigned_agent_id IS NOT NULL)",
            name="ck_task_single_assignee",
        ),
    )
    op.create_index("ix_tasks_workspace_status", "tasks", ["workspace_id", "status"])
    op.create_index("ix_tasks_objective_position", "tasks", ["objective_id", "position"])

    op.create_table(
        "audit_events",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("actor_user_id", uuid, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("resource_type", sa.String(80), nullable=False),
        sa.Column("resource_id", uuid, nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
    )
    op.create_index("ix_audit_workspace_created", "audit_events", ["workspace_id", "created_at"])
    op.create_index("ix_audit_resource", "audit_events", ["resource_type", "resource_id"])

    for table in ("objectives", "agents", "tasks", "audit_events"):
        op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY')

    tenant_predicate = """
        organisation_id = NULLIF(current_setting('app.organisation_id', true), '')::uuid
        AND workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid
    """
    for table in ("objectives", "agents", "tasks"):
        op.execute(
            f"""
            CREATE POLICY {table}_tenant_scope ON {table}
            FOR ALL
            USING ({tenant_predicate})
            WITH CHECK ({tenant_predicate})
            """
        )

    op.execute(
        f"""
        CREATE POLICY audit_events_tenant_read ON audit_events
        FOR SELECT USING ({tenant_predicate})
        """
    )
    op.execute(
        f"""
        CREATE POLICY audit_events_tenant_insert ON audit_events
        FOR INSERT WITH CHECK ({tenant_predicate})
        """
    )
    op.execute("GRANT SELECT, INSERT, UPDATE ON objectives, agents, tasks TO pentagon_app")
    op.execute("GRANT SELECT, INSERT ON audit_events TO pentagon_app")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    op.drop_table("audit_events")
    op.drop_table("tasks")
    op.drop_table("agents")
    op.drop_table("objectives")
