"""Add one-time rotating refresh tokens to revocable sessions.

Revision ID: 0008_refresh_token_rotation
Revises: 0007_auth_sessions
"""
import sqlalchemy as sa
from alembic import op

revision = "0008_refresh_token_rotation"
down_revision = "0007_auth_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.add_column("auth_sessions", sa.Column("refresh_token_hash", sa.String(64), nullable=True))
    op.add_column(
        "auth_sessions",
        sa.Column("refresh_reuse_detected_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_unique_constraint(
        "uq_auth_sessions_refresh_token_hash", "auth_sessions", ["refresh_token_hash"]
    )
    op.execute("""
        CREATE OR REPLACE FUNCTION public.rotate_auth_session(
            p_session_id uuid,
            p_old_hash text,
            p_new_hash text,
            p_now timestamptz
        )
        RETURNS TABLE(status text, session_user_id uuid)
        LANGUAGE plpgsql
        SECURITY DEFINER
        SET search_path = pg_catalog, public
        AS $function$
        DECLARE
            v_user_id uuid;
            v_current_hash text;
            v_expires_at timestamptz;
            v_revoked_at timestamptz;
        BEGIN
            SELECT s.user_id, s.refresh_token_hash, s.expires_at, s.revoked_at
            INTO v_user_id, v_current_hash, v_expires_at, v_revoked_at
            FROM public.auth_sessions AS s
            WHERE s.id = p_session_id
            FOR UPDATE;

            IF NOT FOUND THEN
                RETURN QUERY SELECT 'invalid'::text, NULL::uuid;
                RETURN;
            END IF;

            IF v_revoked_at IS NOT NULL THEN
                RETURN QUERY SELECT 'revoked'::text, NULL::uuid;
                RETURN;
            END IF;

            IF v_expires_at <= p_now THEN
                UPDATE public.auth_sessions
                SET revoked_at = p_now, revoke_reason = 'expired'
                WHERE id = p_session_id;
                RETURN QUERY SELECT 'expired'::text, NULL::uuid;
                RETURN;
            END IF;

            IF v_current_hash IS NULL OR v_current_hash <> p_old_hash THEN
                UPDATE public.auth_sessions
                SET revoked_at = p_now,
                    revoke_reason = 'refresh_reuse',
                    refresh_reuse_detected_at = p_now
                WHERE id = p_session_id;
                RETURN QUERY SELECT 'reused'::text, NULL::uuid;
                RETURN;
            END IF;

            UPDATE public.auth_sessions
            SET refresh_token_hash = p_new_hash
            WHERE id = p_session_id;

            RETURN QUERY SELECT 'rotated'::text, v_user_id;
        END
        $function$
    """)
    op.execute(
        "REVOKE ALL ON FUNCTION public.rotate_auth_session(uuid, text, text, timestamptz) FROM PUBLIC"
    )
    op.execute(
        "GRANT EXECUTE ON FUNCTION public.rotate_auth_session(uuid, text, text, timestamptz) TO pentagon_app"
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    op.execute(
        "REVOKE EXECUTE ON FUNCTION public.rotate_auth_session(uuid, text, text, timestamptz) FROM pentagon_app"
    )
    op.execute("DROP FUNCTION public.rotate_auth_session(uuid, text, text, timestamptz)")
    op.drop_constraint("uq_auth_sessions_refresh_token_hash", "auth_sessions", type_="unique")
    op.drop_column("auth_sessions", "refresh_reuse_detected_at")
    op.drop_column("auth_sessions", "refresh_token_hash")
