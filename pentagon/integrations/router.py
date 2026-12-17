from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.core.database import get_session
from pentagon.core.request_context import RequestContext
from pentagon.governance.service import record_event
from pentagon.identity.dependencies import require_permission
from pentagon.integrations.models import IntegrationRecord
from pentagon.integrations.schemas import IntegrationCreate, IntegrationRead, IntegrationUpdate

router = APIRouter(prefix="/integrations", tags=["integrations"])


@router.get("", response_model=list[IntegrationRead])
async def list_integrations(
    context: RequestContext = Depends(require_permission("integration.read")),
    session: AsyncSession = Depends(get_session),
) -> list[IntegrationRecord]:
    statement = (
        select(IntegrationRecord)
        .where(
            IntegrationRecord.organisation_id == context.organisation_id,
            IntegrationRecord.workspace_id == context.workspace_id,
        )
        .order_by(IntegrationRecord.name)
    )
    return list((await session.scalars(statement)).all())


@router.post("", response_model=IntegrationRead, status_code=status.HTTP_201_CREATED)
async def create_integration(
    payload: IntegrationCreate,
    context: RequestContext = Depends(require_permission("integration.manage")),
    session: AsyncSession = Depends(get_session),
) -> IntegrationRecord:
    existing = await session.scalar(
        select(IntegrationRecord.id).where(
            IntegrationRecord.organisation_id == context.organisation_id,
            IntegrationRecord.workspace_id == context.workspace_id,
            IntegrationRecord.provider_key == payload.provider_key,
        )
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="An integration with this provider key already exists.")

    integration = IntegrationRecord(
        organisation_id=context.organisation_id,
        workspace_id=context.workspace_id,
        created_by=context.user_id,
        name=payload.name,
        provider_key=payload.provider_key,
        category=payload.category,
        service_identity=payload.service_identity,
        secret_reference=payload.secret_reference,
        notes=payload.notes,
        status="draft",
    )
    session.add(integration)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=409, detail="An integration with this provider key already exists."
        ) from None

    await record_event(
        session,
        context,
        event_type="integration.created",
        resource_type="integration",
        resource_id=integration.id,
        metadata={
            "provider_key": integration.provider_key,
            "category": integration.category,
            "has_secret_reference": integration.secret_reference is not None,
        },
    )
    await session.flush()
    await session.refresh(integration)
    await session.commit()
    return integration


@router.patch("/{integration_id}", response_model=IntegrationRead)
async def update_integration(
    integration_id: UUID,
    payload: IntegrationUpdate,
    context: RequestContext = Depends(require_permission("integration.manage")),
    session: AsyncSession = Depends(get_session),
) -> IntegrationRecord:
    integration = await session.scalar(
        select(IntegrationRecord).where(
            IntegrationRecord.id == integration_id,
            IntegrationRecord.organisation_id == context.organisation_id,
            IntegrationRecord.workspace_id == context.workspace_id,
        )
    )
    if integration is None:
        raise HTTPException(status_code=404, detail="Integration not found.")

    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        return integration
    for field in ("name", "category", "notes", "status"):
        if field in changes and changes[field] is None:
            raise HTTPException(status_code=422, detail=f"{field} cannot be null.")
    if changes.get("status", integration.status) == "active":
        service_identity = changes.get("service_identity", integration.service_identity)
        if not service_identity:
            raise HTTPException(
                status_code=409,
                detail="Active integrations require a scoped service identity.",
            )

    for field, value in changes.items():
        setattr(integration, field, value)
    await record_event(
        session,
        context,
        event_type="integration.updated",
        resource_type="integration",
        resource_id=integration.id,
        metadata={"fields": sorted(changes), "status": integration.status},
    )
    await session.flush()
    await session.refresh(integration)
    await session.commit()
    return integration
