from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.core.database import get_session
from pentagon.core.request_context import RequestContext
from pentagon.governance.service import record_event
from pentagon.identity.dependencies import require_permission
from pentagon.work.models import Agent
from pentagon.work.schemas import AgentCreate, AgentRead, AgentUpdate

router = APIRouter(tags=["agents"])


@router.get("/agents", response_model=list[AgentRead])
async def list_agents(
    context: RequestContext = Depends(require_permission("agent.read")),
    session: AsyncSession = Depends(get_session),
) -> list[Agent]:
    statement = (
        select(Agent)
        .where(
            Agent.organisation_id == context.organisation_id,
            Agent.workspace_id == context.workspace_id,
        )
        .order_by(Agent.name)
    )
    return list((await session.scalars(statement)).all())


@router.post("/agents", response_model=AgentRead, status_code=status.HTTP_201_CREATED)
async def register_agent(
    payload: AgentCreate,
    context: RequestContext = Depends(require_permission("agent.manage")),
    session: AsyncSession = Depends(get_session),
) -> Agent:
    existing = await session.scalar(
        select(Agent).where(
            Agent.organisation_id == context.organisation_id,
            Agent.workspace_id == context.workspace_id,
            Agent.agent_key == payload.agent_key,
        )
    )
    if existing:
        raise HTTPException(status_code=409, detail="An agent with this key already exists.")

    capabilities = [value.strip() for value in payload.capabilities if value.strip()]
    if not capabilities:
        raise HTTPException(status_code=422, detail="At least one non-empty capability is required.")

    agent = Agent(
        organisation_id=context.organisation_id,
        workspace_id=context.workspace_id,
        created_by=context.user_id,
        agent_key=payload.agent_key,
        name=payload.name.strip(),
        description=payload.description,
        version=payload.version,
        status="draft",
        execution_mode="advisory",
        capabilities=capabilities,
        requested_tools=[value.strip() for value in payload.requested_tools if value.strip()],
        tool_grants=[],
    )
    session.add(agent)
    try:
        await session.flush()
    except IntegrityError:
        await session.rollback()
        raise HTTPException(status_code=409, detail="An agent with this key already exists.") from None

    await record_event(
        session,
        context,
        event_type="agent.registered",
        resource_type="agent",
        resource_id=agent.id,
        metadata={
            "agent_key": agent.agent_key,
            "execution_mode": agent.execution_mode,
            "requested_tools_count": len(agent.requested_tools),
        },
    )
    await session.flush()
    await session.refresh(agent)
    await session.flush()
    await session.refresh(agent)
    await session.commit()
    return agent


@router.patch("/agents/{agent_id}", response_model=AgentRead)
async def update_agent(
    agent_id: UUID,
    payload: AgentUpdate,
    context: RequestContext = Depends(require_permission("agent.manage")),
    session: AsyncSession = Depends(get_session),
) -> Agent:
    agent = await session.scalar(
        select(Agent).where(
            Agent.id == agent_id,
            Agent.organisation_id == context.organisation_id,
            Agent.workspace_id == context.workspace_id,
        )
    )
    if agent is None:
        raise HTTPException(status_code=404, detail="Agent not found.")

    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        return agent
    for field in ("name", "version", "status", "capabilities", "requested_tools"):
        if field in changes and changes[field] is None:
            raise HTTPException(status_code=422, detail=f"{field} cannot be null.")
    if "capabilities" in changes:
        changes["capabilities"] = [value.strip() for value in changes["capabilities"] if value.strip()]
        if not changes["capabilities"]:
            raise HTTPException(status_code=422, detail="At least one non-empty capability is required.")
    if "requested_tools" in changes:
        changes["requested_tools"] = [value.strip() for value in changes["requested_tools"] if value.strip()]
    if changes.get("status") == "active" and (agent.execution_mode != "advisory" or agent.tool_grants):
        raise HTTPException(status_code=409, detail="Only no-tool advisory agents can be activated.")

    for field, value in changes.items():
        setattr(agent, field, value)
    await record_event(
        session,
        context,
        event_type="agent.updated",
        resource_type="agent",
        resource_id=agent.id,
        metadata={"fields": sorted(changes)},
    )
    await session.commit()
    return agent
