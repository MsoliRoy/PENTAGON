"""Tighten credential-table RLS and drop an unused DELETE grant.

Revision ID: 0016_security_hardening
Revises: 0015_integration_registry
"""

from alembic import op

revision = "0016_security_hardening"
down_revision = "0015_integration_registry"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return

    # Least privilege: passkey removal is a soft revoke (UPDATE), never DELETE.
    op.execute("REVOKE DELETE ON passkey_credentials FROM pentagon_app")

    # Force RLS on the credential tables so no future owner-role function can
    # bypass tenant/user scoping. auth_sessions intentionally stays un-forced
    # because the refresh-rotation SECURITY DEFINER function must bypass it.
    op.execute("ALTER TABLE passkey_credentials FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE webauthn_challenges FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE mfa_recovery_codes FORCE ROW LEVEL SECURITY")


def downgrade() -> None:
    if op.get_bind().dialect.name != "postgresql":
        return

    op.execute("GRANT DELETE ON passkey_credentials TO pentagon_app")
    op.execute("ALTER TABLE passkey_credentials NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE webauthn_challenges NO FORCE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE mfa_recovery_codes NO FORCE ROW LEVEL SECURITY")
