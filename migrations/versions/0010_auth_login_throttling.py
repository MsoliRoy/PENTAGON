"""Add account-keyed login throttling.

Revision ID: 0010_auth_login_throttling
Revises: 0009_passkeys_and_mfa
"""
import sqlalchemy as sa
from alembic import op

revision = "0010_auth_login_throttling"
down_revision = "0009_passkeys_and_mfa"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "auth_login_attempts",
        sa.Column("identifier_hash", sa.String(length=64), primary_key=True),
        sa.Column("window_started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_auth_login_attempts_updated_at",
        "auth_login_attempts",
        ["updated_at"],
    )
    if op.get_bind().dialect.name == "postgresql":
        # Pre-authentication state has no user/tenant context; access is restricted
        # to the runtime role and the table contains only keyed identifier digests.
        op.execute("REVOKE ALL ON TABLE auth_login_attempts FROM PUBLIC")
        op.execute(
            "GRANT SELECT, INSERT, UPDATE, DELETE ON TABLE auth_login_attempts TO pentagon_app"
        )


def downgrade() -> None:
    op.drop_index("ix_auth_login_attempts_updated_at", table_name="auth_login_attempts")
    op.drop_table("auth_login_attempts")
