from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from pentagon.core.database import Base


class IntegrationRecord(Base):
    __tablename__ = "integration_records"
    __table_args__ = (
        UniqueConstraint(
            "organisation_id",
            "workspace_id",
            "provider_key",
            name="uq_integration_workspace_provider",
        ),
        CheckConstraint(
            "category IN ('engineering', 'family_office', 'source_control', "
            "'model_provider', 'other')",
            name="ck_integration_category",
        ),
        CheckConstraint(
            "status IN ('draft', 'active', 'disabled')",
            name="ck_integration_status",
        ),
        Index("ix_integration_records_workspace_status", "workspace_id", "status"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    organisation_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("organisations.id"), nullable=False
    )
    workspace_id: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("workspaces.id"), nullable=False
    )
    created_by: Mapped[UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("users.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    provider_key: Mapped[str] = mapped_column(String(80), nullable=False)
    category: Mapped[str] = mapped_column(String(32), nullable=False, default="other")
    service_identity: Mapped[str | None] = mapped_column(String(160), nullable=True)
    secret_reference: Mapped[str | None] = mapped_column(String(240), nullable=True)
    notes: Mapped[str] = mapped_column(Text, nullable=False, default="")
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
