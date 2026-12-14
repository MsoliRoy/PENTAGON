"""Add tenant-scoped Mesa simulation runs and worker capability isolation.

Revision ID: 0013_foresight_simulation
Revises: 0012_workspace_budgets
"""

import sqlalchemy as sa
from alembic import op

revision = "0013_foresight_simulation"
down_revision = "0012_workspace_budgets"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    uuid = sa.Uuid(as_uuid=True)
    now = sa.func.now()

    op.add_column(
        "worker_credentials",
        sa.Column("worker_kind", sa.String(24), nullable=False, server_default="advisory"),
    )
    op.create_check_constraint(
        "ck_worker_credentials_kind",
        "worker_credentials",
        "worker_kind IN ('advisory', 'simulation')",
    )

    op.execute("DROP FUNCTION public.lookup_worker_credential(text)")
    op.execute(
        """
        CREATE FUNCTION public.lookup_worker_credential(p_token_hash text)
        RETURNS TABLE (
            id uuid,
            organisation_id uuid,
            workspace_id uuid,
            is_active boolean,
            worker_kind text
        )
        LANGUAGE sql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $function$
            SELECT credential.id, credential.organisation_id,
                   credential.workspace_id, credential.is_active,
                   credential.worker_kind::text
            FROM public.worker_credentials AS credential
            WHERE credential.token_hash = p_token_hash
            LIMIT 1
        $function$
        """
    )
    op.execute("REVOKE ALL ON FUNCTION public.lookup_worker_credential(text) FROM PUBLIC")
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.lookup_worker_credential(text) TO pentagon_app"
    )

    op.create_table(
        "simulation_scenarios",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("created_by", uuid, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("scenario_key", sa.String(80), nullable=False),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.UniqueConstraint(
            "organisation_id", "workspace_id", "scenario_key",
            name="uq_simulation_scenario_workspace_key",
        ),
        sa.CheckConstraint(
            "status IN ('draft', 'published', 'archived')",
            name="ck_simulation_scenario_status",
        ),
    )
    op.create_index(
        "ix_simulation_scenarios_workspace_status",
        "simulation_scenarios",
        ["workspace_id", "status"],
    )

    op.create_table(
        "simulation_scenario_versions",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("scenario_id", uuid, sa.ForeignKey("simulation_scenarios.id"), nullable=False),
        sa.Column("created_by", uuid, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("version", sa.Integer(), nullable=False),
        sa.Column("scenario_type", sa.String(32), nullable=False),
        sa.Column(
            "specification", sa.JSON(), nullable=False,
            server_default=sa.text("'{}'::json"),
        ),
        sa.Column("specification_hash", sa.String(64), nullable=False),
        sa.Column("is_published", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.UniqueConstraint("scenario_id", "version", name="uq_simulation_scenario_version"),
        sa.CheckConstraint(
            "scenario_type IN ('trade', 'tax-investment')",
            name="ck_simulation_scenario_type",
        ),
        sa.CheckConstraint("version >= 1", name="ck_simulation_scenario_version_positive"),
    )
    op.create_index(
        "ix_simulation_scenario_versions_workspace",
        "simulation_scenario_versions",
        ["workspace_id", "scenario_id", "version"],
    )

    op.create_table(
        "simulation_runs",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("scenario_id", uuid, sa.ForeignKey("simulation_scenarios.id"), nullable=False),
        sa.Column(
            "scenario_version_id", uuid,
            sa.ForeignKey("simulation_scenario_versions.id"), nullable=False,
        ),
        sa.Column("requested_by", uuid, sa.ForeignKey("users.id"), nullable=False),
        sa.Column(
            "approval_request_id", uuid,
            sa.ForeignKey("approval_requests.id"), nullable=True,
        ),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("request_hash", sa.String(64), nullable=False),
        sa.Column("scenario_type", sa.String(32), nullable=False),
        sa.Column("seed", sa.Integer(), nullable=False),
        sa.Column("steps", sa.Integer(), nullable=False),
        sa.Column("manifest", sa.JSON(), nullable=False),
        sa.Column("manifest_hash", sa.String(64), nullable=False),
        sa.Column("status", sa.String(32), nullable=False, server_default="awaiting_approval"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("max_attempts", sa.Integer(), nullable=False, server_default="2"),
        sa.Column("hard_deadline_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lease_generation", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("event_sequence", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "worker_credential_id", uuid,
            sa.ForeignKey("worker_credentials.id"), nullable=True,
        ),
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
            name="uq_simulation_run_idempotency_scope",
        ),
        sa.CheckConstraint(
            "status IN ('awaiting_approval', 'queued', 'claimed', 'running', "
            "'cancelling', 'reconciliation_required', 'completed', 'failed', 'cancelled')",
            name="ck_simulation_run_status",
        ),
        sa.CheckConstraint(
            "attempt_count >= 0 AND attempt_count <= max_attempts",
            name="ck_simulation_run_attempt_count",
        ),
        sa.CheckConstraint(
            "max_attempts BETWEEN 1 AND 3",
            name="ck_simulation_run_max_attempts",
        ),
        sa.CheckConstraint("steps BETWEEN 1 AND 1000", name="ck_simulation_run_steps"),
        sa.CheckConstraint("seed BETWEEN 0 AND 2147483647", name="ck_simulation_run_seed"),
        sa.CheckConstraint(
            "lease_generation >= 0 AND event_sequence >= 0",
            name="ck_simulation_run_counters",
        ),
        sa.CheckConstraint(
            "scenario_type IN ('trade', 'tax-investment')",
            name="ck_simulation_run_scenario_type",
        ),
    )
    op.create_index(
        "ix_simulation_runs_workspace_status_created",
        "simulation_runs",
        ["workspace_id", "status", "created_at"],
    )
    op.create_index("ix_simulation_runs_queue", "simulation_runs", ["status", "created_at"])
    op.create_index("ix_simulation_runs_approval", "simulation_runs", ["approval_request_id"])

    op.create_table(
        "simulation_run_events",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("run_id", uuid, sa.ForeignKey("simulation_runs.id"), nullable=False),
        sa.Column("attempt_generation", sa.Integer(), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(80), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False, server_default=sa.text("'{}'::json")),
        sa.Column("provider_event_id", sa.String(160), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.UniqueConstraint("run_id", "sequence", name="uq_simulation_run_event_sequence"),
        sa.UniqueConstraint("run_id", "provider_event_id", name="uq_simulation_provider_event"),
        sa.CheckConstraint("attempt_generation >= 0", name="ck_simulation_event_generation"),
        sa.CheckConstraint("sequence >= 1", name="ck_simulation_event_sequence_positive"),
    )
    op.create_index(
        "ix_simulation_run_events_workspace",
        "simulation_run_events",
        ["workspace_id", "run_id", "sequence"],
    )

    op.create_table(
        "simulation_results",
        sa.Column("id", uuid, primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("organisation_id", uuid, sa.ForeignKey("organisations.id"), nullable=False),
        sa.Column("workspace_id", uuid, sa.ForeignKey("workspaces.id"), nullable=False),
        sa.Column("run_id", uuid, sa.ForeignKey("simulation_runs.id"), nullable=False),
        sa.Column("accepted_attempt_generation", sa.Integer(), nullable=False),
        sa.Column("manifest_hash", sa.String(64), nullable=False),
        sa.Column("result_hash", sa.String(64), nullable=False),
        sa.Column("result_payload", sa.JSON(), nullable=False),
        sa.Column("accepted_at", sa.DateTime(timezone=True), nullable=False, server_default=now),
        sa.UniqueConstraint("run_id", name="uq_simulation_result_run"),
        sa.CheckConstraint(
            "accepted_attempt_generation >= 1",
            name="ck_simulation_result_generation",
        ),
    )
    op.create_index(
        "ix_simulation_results_workspace_created",
        "simulation_results",
        ["workspace_id", "accepted_at"],
    )

    tenant_predicate = """
        organisation_id = NULLIF(current_setting('app.organisation_id', true), '')::uuid
        AND workspace_id = NULLIF(current_setting('app.workspace_id', true), '')::uuid
    """
    tables = (
        "simulation_scenarios",
        "simulation_scenario_versions",
        "simulation_runs",
        "simulation_run_events",
        "simulation_results",
    )
    for table in tables:
        op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')
        op.execute(f'ALTER TABLE "{table}" FORCE ROW LEVEL SECURITY')
        op.execute(
            f"""
            CREATE POLICY {table}_tenant_scope ON {table}
            FOR ALL USING ({tenant_predicate}) WITH CHECK ({tenant_predicate})
            """
        )

    op.execute("GRANT SELECT, INSERT, UPDATE ON simulation_scenarios TO pentagon_app")
    op.execute("GRANT SELECT, INSERT ON simulation_scenario_versions TO pentagon_app")
    op.execute("GRANT SELECT, INSERT, UPDATE ON simulation_runs TO pentagon_app")
    op.execute("GRANT SELECT, INSERT ON simulation_run_events TO pentagon_app")
    op.execute("GRANT SELECT, INSERT ON simulation_results TO pentagon_app")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.drop_table("simulation_results")
    op.drop_table("simulation_run_events")
    op.drop_table("simulation_runs")
    op.drop_table("simulation_scenario_versions")
    op.drop_table("simulation_scenarios")

    op.execute("DROP FUNCTION public.lookup_worker_credential(text)")
    op.drop_constraint("ck_worker_credentials_kind", "worker_credentials", type_="check")
    op.drop_column("worker_credentials", "worker_kind")
    op.execute(
        """
        CREATE FUNCTION public.lookup_worker_credential(p_token_hash text)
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
        """
    )
    op.execute("REVOKE ALL ON FUNCTION public.lookup_worker_credential(text) FROM PUBLIC")
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.lookup_worker_credential(text) TO pentagon_app"
    )
