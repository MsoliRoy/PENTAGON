"""Add request correlation ID to audit events.

Revision ID: 0014_audit_correlation
Revises: 0013_foresight_simulation
"""

import sqlalchemy as sa
from alembic import op

revision = "0014_audit_correlation"
down_revision = "0013_integration_registry"
branch_labels = None
depends_on = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    op.add_column(
        "audit_events",
        sa.Column("correlation_id", sa.String(128), nullable=True),
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return
    op.drop_column("audit_events", "correlation_id")
