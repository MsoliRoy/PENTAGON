"""Add scoped worker credentials, agent run queue and lease event records.

Revision ID: 0005_agent_runtime_control
Revises: 0004_policy_approvals
"""
import sqlalchemy as sa
from alembic import op

revision = "0005_agent_runtime_control"
down_revision = "0004_policy_approvals"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    uuid = sa.Uuid(as_uuid=True)
    now = sa.func.now()
    op.create_table(
        "worker_credentials",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("created_by", uuid, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.UniqueConstraint("token_hash", name="uq_worker_credential_token_hash"),
    )
    op.create_index(
        "ix_worker_credentials_workspace_active", "worker_credentials", ["workspace_id", "is_active"]
    )

    op.create_table(
        "agent_runs",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("task_id", uuid, sa.ForeignKey("tasks.id"), nullable=False),
        sa.Column("agent_id", uuid, sa.ForeignKey("agents.id"), nullable=False),
        sa.Column("requested_by", uuid, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("approval_request_id", uuid, sa.ForeignKey("approval_requests.id"), nullable=True),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="awaiting_approval"),
        sa.Column("input_payload", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("input_hash", sa.String(64), nullable=False),
        sa.Column("output_payload", sa.JSON(), nullable=True),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="3"),
        sa.Column("max_runtime_seconds", sa.Integer(), nullable=False, server_default="900"),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("hard_deadline_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("worker_credential_id", uuid, sa.ForeignKey("worker_credentials.id"), nullable=True),
        sa.Column("worker_instance_id", sa.String(120), nullable=True),
        sa.Column("lease_token_hash", sa.String(64), nullable=True),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancel_requested_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error_code", sa.String(80), nullable=True),
        sa.Column("last_error_message", sa.String(1000), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.UniqueConstraint(
            "organisation_id", "workspace_id", "idempotency_key",
            name="uq_agent_run_idempotency_scope",
        ),
        sa.CheckConstraint(
            "status IN ('awaiting_approval', 'queued', 'claimed', 'running', 'succeeded', 'failed', 'cancelled')",
            name="ck_agent_run_status",
        ),
        sa.CheckConstraint("attempt_count >= 0 AND attempt_count <= max_attempts", name="ck_agent_run_attempts"),
        sa.CheckConstraint("max_attempts BETWEEN 1 AND 5", name="ck_agent_run_max_attempts"),
        sa.CheckConstraint("max_runtime_seconds BETWEEN 30 AND 7200", name="ck_agent_run_max_runtime"),
    )
    op.create_index(
        "ix_agent_runs_workspace_status_created", "agent_runs", ["workspace_id", "status", "created_at"]
    )
    op.create_index("ix_agent_runs_queue", "agent_runs", ["status", "next_attempt_at", "created_at"])
    op.create_index("ix_agent_runs_approval", "agent_runs", ["approval_request_id"])

    op.create_table(
        "agent_run_events",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("run_id", uuid, sa.ForeignKey("agent_runs.id"), nullable=False),
        sa.Column("actor_user_id", uuid, sa.ForeignKey("users.id"), nullable=True),
        sa.Column("worker_credential_id", uuid, sa.ForeignKey("worker_credentials.id"), nullable=True),
        sa.Column("worker_instance_id", sa.String(120), nullable=True),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("metadata_json", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
    )
    op.create_index(
        "ix_agent_run_events_run_created", "agent_run_events", ["run_id", "created_at"]
    )
    op.create_index(
        "ix_agent_run_events_workspace_created", "agent_run_events", ["workspace_id", "created_at"]
    )

    tenant_predicate = """
        organisation_id = NULLIF(current_setting('app.organisation_id', true), '')::uuid
        AND workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid
    """
    # The narrowly scoped SECURITY DEFINER token lookup is owned by the
    # migration role. Do not FORCE RLS on this table: ordinary pentagon_app
    # queries still use RLS, while that trusted function owner can resolve a
    # token hash before the request's tenant scope is known.
    for table in ("worker_credentials", "agent_runs", "agent_run_events"):
        op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')
    for table in ("agent_runs", "agent_run_events"):
        op.execute(f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY')
    for table in ("worker_credentials", "agent_runs"):
        op.execute(f"""
            CREATE POLICY {table}_tenant_scope ON {table}
            FOR ALL USING ({tenant_predicate}) WITH CHECK ({tenant_predicate})
        """)
    op.execute(f"""
        CREATE POLICY agent_run_events_tenant_read ON agent_run_events
        FOR SELECT USING ({tenant_predicate})
    """)
    op.execute(f"""
        CREATE POLICY agent_run_events_tenant_insert ON agent_run_events
        FOR INSERT WITH CHECK ({tenant_predicate})
    """)

    op.execute("GRANT SELECT, INSERT, UPDATE ON worker_credentials TO pentagon_app")
    op.execute("GRANT SELECT, INSERT, UPDATE ON agent_runs TO pentagon_app")
    op.execute("GRANT SELECT, INSERT ON agent_run_events TO pentagon_app")

    op.execute("""
        CREATE OR REPLACE FUNCTION public.lookup_worker_credential(p_token_hash text)
        RETURNS TABLE (
            id uuid,
            organisation_id uuid,
            workspace_id uuid,
            is_active boolean
        )
        LANGUAGE sql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $function$
            SELECT credential.id, credential.organisation_id,
                   credential.workspace_id, credential.is_active
            FROM public.worker_credentials AS credential
            WHERE credential.token_hash = p_token_hash
            LIMIT 1
        $function$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.lookup_worker_credential(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION public.lookup_worker_credential(text) TO pentagon_app")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    op.execute("REVOKE EXECUTE ON FUNCTION public.lookup_worker_credential(text) FROM pentagon_app")
    op.execute("DROP FUNCTION public.lookup_worker_credential(text)")
    op.drop_table("agent_run_events")
    op.drop_table("agent_runs")
    op.drop_table("worker_credentials")
