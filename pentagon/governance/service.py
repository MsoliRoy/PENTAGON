from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.core.request_context import RequestContext
from pentagon.governance.models import AuditEvent


async def record_event(
    session: AsyncSession,
    context: RequestContext,
    *,
    event_type: str,
    resource_type: str,
    resource_id: UUID,
    metadata: dict[str, object] | None = None,
) -> None:
    session.add(
        AuditEvent(
            organisation_id=context.organisation_id,
            workspace_id=context.workspace_id,
            actor_user_id=context.user_id,
            event_type=event_type,
            resource_type=resource_type,
            resource_id=resource_id,
            correlation_id=context.correlation_id[:128],
            metadata_json=metadata or {},
        )
    )
