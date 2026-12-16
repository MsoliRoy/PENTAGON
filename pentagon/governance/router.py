from uuid import UUID

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.core.database import get_session
from pentagon.core.request_context import RequestContext
from pentagon.governance.models import AuditEvent
from pentagon.identity.dependencies import require_permission
from pentagon.identity.models import User

router = APIRouter(tags=["audit"])


@router.get("/audit/events")
async def list_audit_events(
    resource_type: str | None = Query(default=None, max_length=80),
    resource_id: UUID | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    context: RequestContext = Depends(require_permission("audit.read")),
    session: AsyncSession = Depends(get_session),
) -> list[dict[str, object]]:
    statement = (
        select(AuditEvent, User.display_name)
        .outerjoin(User, User.id == AuditEvent.actor_user_id)
        .where(
            AuditEvent.organisation_id == context.organisation_id,
            AuditEvent.workspace_id == context.workspace_id,
        )
        .order_by(AuditEvent.created_at.desc())
        .limit(limit)
    )
    if resource_type:
        statement = statement.where(AuditEvent.resource_type == resource_type)
    if resource_id:
        statement = statement.where(AuditEvent.resource_id == resource_id)
    rows = (await session.execute(statement)).all()
    return [
        {
            "id": event.id,
            "organisation_id": event.organisation_id,
            "workspace_id": event.workspace_id,
            "actor_user_id": event.actor_user_id,
            "actor_display_name": actor_display_name,
            "event_type": event.event_type,
            "resource_type": event.resource_type,
            "resource_id": event.resource_id,
            "correlation_id": event.correlation_id,
            "metadata": event.metadata_json,
            "created_at": event.created_at,
        }
        for event, actor_display_name in rows
    ]
