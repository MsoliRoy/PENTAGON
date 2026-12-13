from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.core.database import get_session
from pentagon.core.request_context import RequestContext
from pentagon.identity.dependencies import require_permission
from pentagon.integrations.schemas import (
    IntegrationCatalogRead,
    IntegrationRegister,
    IntegrationRegistrationRead,
)
from pentagon.integrations.service import (
    IntegrationAlreadyRegistered,
    list_integration_catalog,
    register_integration_plan,
)

router = APIRouter(tags=["integrations"])


@router.get("/integrations", response_model=list[IntegrationCatalogRead])
async def get_integrations(
    context: RequestContext = Depends(require_permission("integration.read")),
    session: AsyncSession = Depends(get_session),
) -> list[IntegrationCatalogRead]:
    return await list_integration_catalog(session, context)


@router.post(
    "/integrations",
    response_model=IntegrationRegistrationRead,
    status_code=status.HTTP_201_CREATED,
)
async def register_integration(
    payload: IntegrationRegister,
    context: RequestContext = Depends(require_permission("integration.manage")),
    session: AsyncSession = Depends(get_session),
) -> IntegrationRegistrationRead:
    try:
        connection = await register_integration_plan(session, context, payload.system_key)
        await session.commit()
        await session.refresh(connection)
    except IntegrationAlreadyRegistered:
        await session.rollback()
        raise HTTPException(
            status_code=409,
            detail="This system is already registered in this workspace.",
        ) from None
    except IntegrityError:
        await session.rollback()
        raise HTTPException(
            status_code=409,
            detail="This system is already registered in this workspace.",
        ) from None

    return IntegrationRegistrationRead(
        id=connection.id,
        system_key=payload.system_key,
        status=connection.status,
        created_at=connection.created_at,
    )
