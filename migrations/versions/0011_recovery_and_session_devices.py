"""Add MFA recovery codes and session device metadata.

Revision ID: 0011_recovery_and_session_devices
Revises: 0010_auth_login_throttling
"""
import sqlalchemy as sa
from alembic import op

revision = "0011_recovery_and_session_devices"
down_revision = "0010_auth_login_throttling"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "auth_sessions",
        sa.Column("user_agent", sa.String(length=512), nullable=True),
    )
    op.create_table(
        "mfa_recovery_codes",
        sa.Column(
            "id",
            sa.Uuid(as_uuid=True),
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("code_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.UniqueConstraint("code_hash", name="uq_mfa_recovery_code_hash"),
    )
    op.create_index("ix_mfa_recovery_codes_user_id", "mfa_recovery_codes", ["user_id"])
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE mfa_recovery_codes ENABLE ROW LEVEL SECURITY")
        op.execute("""
            CREATE POLICY mfa_recovery_codes_user_scope ON mfa_recovery_codes
            FOR ALL
            USING (user_id = NULLIF(current_setting('app.user_id', true), '')::uuid)
            WITH CHECK (user_id = NULLIF(current_setting('app.user_id', true), '')::uuid)
        """)
        op.execute("GRANT SELECT, INSERT, UPDATE ON mfa_recovery_codes TO pentagon_app")


def downgrade() -> None:
    op.drop_table("mfa_recovery_codes")
    op.drop_column("auth_sessions", "user_agent")
