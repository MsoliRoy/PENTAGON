from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.core.request_context import RequestContext
from pentagon.governance.service import record_event
from pentagon.integrations.catalog import INTEGRATION_CATALOG, INTEGRATIONS_BY_KEY, SystemKey
from pentagon.integrations.models import IntegrationConnection
from pentagon.integrations.schemas import IntegrationCatalogRead


class IntegrationAlreadyRegistered(Exception):
    pass


async def list_integration_catalog(
    session: AsyncSession,
    context: RequestContext,
) -> list[IntegrationCatalogRead]:
    records = await session.scalars(
        select(IntegrationConnection).where(
            IntegrationConnection.organisation_id == context.organisation_id,
            IntegrationConnection.workspace_id == context.workspace_id,
        )
    )
    registered = {item.system_key: item for item in records.all()}

    return [
        IntegrationCatalogRead(
            system_key=definition.system_key,
            display_name=definition.display_name,
            summary=definition.summary,
            data_classification=definition.data_classification,
            readiness_state=definition.readiness_state,
            readiness_note=definition.readiness_note,
            registered=definition.system_key in registered,
            registration_status=(
                registered[definition.system_key].status
                if definition.system_key in registered
                else None
            ),
            registered_at=(
                registered[definition.system_key].created_at
                if definition.system_key in registered
                else None
            ),
        )
        for definition in INTEGRATION_CATALOG
    ]


async def register_integration_plan(
    session: AsyncSession,
    context: RequestContext,
    system_key: SystemKey,
) -> IntegrationConnection:
    definition = INTEGRATIONS_BY_KEY[system_key]
    existing = await session.scalar(
        select(IntegrationConnection).where(
            IntegrationConnection.organisation_id == context.organisation_id,
            IntegrationConnection.workspace_id == context.workspace_id,
            IntegrationConnection.system_key == system_key,
        )
    )
    if existing is not None:
        raise IntegrationAlreadyRegistered

    connection = IntegrationConnection(
        organisation_id=context.organisation_id,
        workspace_id=context.workspace_id,
        system_key=definition.system_key,
        status="planned",
        created_by=context.user_id,
    )
    session.add(connection)
    await session.flush()
    await record_event(
        session,
        context,
        event_type="integration.planned",
        resource_type="integration_connection",
        resource_id=connection.id,
        metadata={
            "system_key": definition.system_key,
            "access_mode": "read_only",
            "status": "planned",
        },
    )
    await session.flush()
    return connection
