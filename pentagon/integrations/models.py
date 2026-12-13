from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from pentagon.core.database import Base


class IntegrationConnection(Base):
    """Workspace-scoped plan record; it is not an active external connection."""

    __tablename__ = "integration_connections"
    __table_args__ = (
        UniqueConstraint(
            "organisation_id",
            "workspace_id",
            "system_key",
            name="uq_integration_connection_workspace_system",
        ),
        CheckConstraint(
            "system_key IN ('oxcart', 'github', 'roy_ai', 'eva', 'orbit', "
            "'hanawi', 'ai_hedge_fund', 'trading', 'ussd', 'cloud')",
            name="ck_integration_connection_system_key",
        ),
        CheckConstraint(
            "status IN ('planned', 'suspended')",
            name="ck_integration_connection_status",
        ),
        Index("ix_integration_connections_workspace", "workspace_id", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    organisation_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organisations.id", ondelete="CASCADE"), nullable=False
    )
    workspace_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("workspaces.id", ondelete="CASCADE"), nullable=False
    )
    system_key: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="planned")
    created_by: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now()
    )
