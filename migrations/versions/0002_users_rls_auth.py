"""Restrict direct user reads and add narrowly scoped authentication lookup.

Revision ID: 0002_users_rls_auth
Revises: 0001_identity_scope
"""
from alembic import op

revision = "0002_users_rls_auth"
down_revision = "0001_identity_scope"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    # The table owner (migration role) is deliberately not subject to FORCE RLS
    # on users. The SECURITY DEFINER function is owned by that trusted role.
    op.execute("CREATE UNIQUE INDEX uq_users_email_lower ON users (lower(email))")
    op.execute("ALTER TABLE users ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY users_self_read ON users
        FOR SELECT USING (
            id = NULLIF(current_setting('app.user_id', true), '')::uuid
        )
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION public.authenticate_user(p_email text)
        RETURNS TABLE (
            id uuid,
            email varchar(320),
            display_name varchar(160),
            password_hash varchar(512),
            is_active boolean
        )
        LANGUAGE sql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $function$
            SELECT u.id, u.email, u.display_name, u.password_hash, u.is_active
            FROM public.users AS u
            WHERE lower(u.email) = lower(p_email)
            LIMIT 1
        $function$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.authenticate_user(text) FROM PUBLIC")
    op.execute("GRANT EXECUTE ON FUNCTION public.authenticate_user(text) TO pentagon_app")


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute("REVOKE EXECUTE ON FUNCTION public.authenticate_user(text) FROM pentagon_app")
    op.execute("DROP FUNCTION public.authenticate_user(text)")
    op.execute("DROP POLICY IF EXISTS users_self_read ON users")
    op.execute("ALTER TABLE users DISABLE ROW LEVEL SECURITY")
    op.execute("DROP INDEX IF EXISTS uq_users_email_lower")
