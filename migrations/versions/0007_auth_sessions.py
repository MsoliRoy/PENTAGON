"""Add server-side revocable authentication sessions.

Revision ID: 0007_auth_sessions
Revises: 0006_model_usage_ledger
"""
import sqlalchemy as sa
from alembic import op

revision = "0007_auth_sessions"
down_revision = "0006_model_usage_ledger"
branch_labels = None
depends_on = None


def upgrade() -> None:
    uuid = sa.Uuid(as_uuid=True)
    op.create_table(
        "auth_sessions",
        sa.Column(
            "id",
            uuid,
            primary_key=True,
            server_default=sa.text("gen_random_uuid()"),
        ),
        sa.Column(
            "user_id",
            uuid,
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoke_reason", sa.String(length=40), nullable=True),
    )
    op.create_index("ix_auth_sessions_user_id", "auth_sessions", ["user_id"])
    op.create_index("ix_auth_sessions_expires_at", "auth_sessions", ["expires_at"])

    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE auth_sessions ENABLE ROW LEVEL SECURITY")
        op.execute("""
            CREATE POLICY auth_sessions_user_scope ON auth_sessions
            FOR ALL
            USING (
                user_id = NULLIF(current_setting('app.user_id', true), '')::uuid
            )
            WITH CHECK (
                user_id = NULLIF(current_setting('app.user_id', true), '')::uuid
            )
        """)
        op.execute("GRANT SELECT, INSERT, UPDATE ON auth_sessions TO pentagon_app")


def downgrade() -> None:
    op.drop_table("auth_sessions")
