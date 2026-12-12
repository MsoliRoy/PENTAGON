from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from pentagon.core.database import get_session
from pentagon.core.request_context import RequestContext
from pentagon.governance.service import record_event
from pentagon.identity.dependencies import require_permission
from pentagon.identity.models import WorkspaceMembership
from pentagon.work.models import Agent, Objective, Task
from pentagon.work.schemas import (
    ObjectiveCreate,
    ObjectiveRead,
    ObjectiveUpdate,
    TaskCreate,
    TaskRead,
    TaskUpdate,
)

router = APIRouter(tags=["objectives", "tasks"])


@router.get("/objectives", response_model=list[ObjectiveRead])
async def list_objectives(
    objective_status: str | None = Query(default=None, alias="status", max_length=24),
    limit: int = Query(default=50, ge=1, le=100),
    context: RequestContext = Depends(require_permission("objective.read")),
    session: AsyncSession = Depends(get_session),
) -> list[Objective]:
    statement = (
        select(Objective)
        .where(
            Objective.organisation_id == context.organisation_id,
            Objective.workspace_id == context.workspace_id,
        )
        .order_by(Objective.created_at.desc())
        .limit(limit)
    )
    if objective_status:
        statement = statement.where(Objective.status == objective_status)
    return list((await session.scalars(statement)).all())


@router.post("/objectives", response_model=ObjectiveRead, status_code=status.HTTP_201_CREATED)
async def create_objective(
    payload: ObjectiveCreate,
    context: RequestContext = Depends(require_permission("objective.create")),
    session: AsyncSession = Depends(get_session),
) -> Objective:
    objective = Objective(
        organisation_id=context.organisation_id,
        workspace_id=context.workspace_id,
        created_by=context.user_id,
        title=payload.title.strip(),
        description=payload.description,
        priority=payload.priority,
        due_at=payload.due_at,
        status="draft",
    )
    session.add(objective)
    await session.flush()
    await record_event(
        session,
        context,
        event_type="objective.created",
        resource_type="objective",
        resource_id=objective.id,
        metadata={"title": objective.title, "priority": objective.priority},
    )
    await session.flush()
    await session.refresh(objective)
    await session.commit()
    return objective


@router.get("/objectives/{objective_id}", response_model=ObjectiveRead)
async def get_objective(
    objective_id: UUID,
    context: RequestContext = Depends(require_permission("objective.read")),
    session: AsyncSession = Depends(get_session),
) -> Objective:
    objective = await session.scalar(
        select(Objective).where(
            Objective.id == objective_id,
            Objective.organisation_id == context.organisation_id,
            Objective.workspace_id == context.workspace_id,
        )
    )
    if objective is None:
        raise HTTPException(status_code=404, detail="Objective not found.")
    return objective


@router.patch("/objectives/{objective_id}", response_model=ObjectiveRead)
async def update_objective(
    objective_id: UUID,
    payload: ObjectiveUpdate,
    context: RequestContext = Depends(require_permission("objective.plan")),
    session: AsyncSession = Depends(get_session),
) -> Objective:
    objective = await session.scalar(
        select(Objective).where(
            Objective.id == objective_id,
            Objective.organisation_id == context.organisation_id,
            Objective.workspace_id == context.workspace_id,
        )
    )
    if objective is None:
        raise HTTPException(status_code=404, detail="Objective not found.")

    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        return objective
    for field in ("title", "priority", "status"):
        if field in changes and changes[field] is None:
            raise HTTPException(status_code=422, detail=f"{field} cannot be null.")

    transitions = {
        "draft": {"active", "cancelled"},
        "active": {"on_hold", "completed", "cancelled"},
        "on_hold": {"active", "cancelled"},
        "completed": set(),
        "cancelled": set(),
    }
    next_status = changes.get("status")
    if next_status and next_status != objective.status:
        if next_status not in transitions[objective.status]:
            raise HTTPException(
                status_code=409,
                detail=f"Objective cannot move from {objective.status} to {next_status}.",
            )
        if next_status == "completed":
            open_tasks = await session.scalar(
                select(func.count())
                .select_from(Task)
                .where(
                    Task.objective_id == objective.id,
                    Task.organisation_id == context.organisation_id,
                    Task.workspace_id == context.workspace_id,
                    Task.status.notin_(["completed", "cancelled"]),
                )
            )
            if open_tasks:
                raise HTTPException(
                    status_code=409,
                    detail="All tasks must be completed or cancelled before closing the objective.",
                )

    for field, value in changes.items():
        setattr(objective, field, value)
    await record_event(
        session,
        context,
        event_type="objective.updated",
        resource_type="objective",
        resource_id=objective.id,
        metadata={"fields": sorted(changes)},
    )
    await session.flush()
    await session.refresh(objective)
    await session.commit()
    return objective


@router.get("/objectives/{objective_id}/tasks", response_model=list[TaskRead])
async def list_objective_tasks(
    objective_id: UUID,
    context: RequestContext = Depends(require_permission("task.read")),
    session: AsyncSession = Depends(get_session),
) -> list[Task]:
    objective = await session.scalar(
        select(Objective).where(
            Objective.id == objective_id,
            Objective.organisation_id == context.organisation_id,
            Objective.workspace_id == context.workspace_id,
        )
    )
    if objective is None:
        raise HTTPException(status_code=404, detail="Objective not found.")
    statement = (
        select(Task)
        .where(
            Task.objective_id == objective_id,
            Task.organisation_id == context.organisation_id,
            Task.workspace_id == context.workspace_id,
        )
        .order_by(Task.position, Task.created_at)
    )
    return list((await session.scalars(statement)).all())


@router.post(
    "/objectives/{objective_id}/tasks",
    response_model=TaskRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_task(
    objective_id: UUID,
    payload: TaskCreate,
    context: RequestContext = Depends(require_permission("objective.plan")),
    session: AsyncSession = Depends(get_session),
) -> Task:
    objective = await session.scalar(
        select(Objective).where(
            Objective.id == objective_id,
            Objective.organisation_id == context.organisation_id,
            Objective.workspace_id == context.workspace_id,
        )
    )
    if objective is None:
        raise HTTPException(status_code=404, detail="Objective not found.")
    if objective.status in {"completed", "cancelled"}:
        raise HTTPException(status_code=409, detail="Tasks cannot be added to a closed objective.")

    if payload.assigned_user_id:
        membership = await session.scalar(
            select(WorkspaceMembership).where(
                WorkspaceMembership.workspace_id == context.workspace_id,
                WorkspaceMembership.user_id == payload.assigned_user_id,
                WorkspaceMembership.status == "active",
            )
        )
        if membership is None:
            raise HTTPException(status_code=422, detail="The selected user is not an active workspace member.")

    if payload.assigned_agent_id:
        agent = await session.scalar(
            select(Agent).where(
                Agent.id == payload.assigned_agent_id,
                Agent.organisation_id == context.organisation_id,
                Agent.workspace_id == context.workspace_id,
                Agent.status == "active",
            )
        )
        if agent is None:
            raise HTTPException(status_code=422, detail="The selected agent is not active in this workspace.")
        if agent.execution_mode != "advisory" or agent.tool_grants:
            raise HTTPException(status_code=409, detail="Only advisory-only agents can be assigned in this release.")

    task = Task(
        organisation_id=context.organisation_id,
        workspace_id=context.workspace_id,
        objective_id=objective.id,
        created_by=context.user_id,
        assigned_user_id=payload.assigned_user_id,
        assigned_agent_id=payload.assigned_agent_id,
        title=payload.title.strip(),
        description=payload.description,
        priority=payload.priority,
        position=payload.position,
        due_at=payload.due_at,
        status="planned",
    )
    session.add(task)
    await session.flush()
    await record_event(
        session,
        context,
        event_type="task.created",
        resource_type="task",
        resource_id=task.id,
        metadata={"objective_id": str(objective.id), "title": task.title},
    )
    await session.flush()
    await session.refresh(task)
    await session.commit()
    return task


@router.get("/tasks", response_model=list[TaskRead])
async def list_tasks(
    task_status: str | None = Query(default=None, alias="status", max_length=24),
    limit: int = Query(default=100, ge=1, le=200),
    context: RequestContext = Depends(require_permission("task.read")),
    session: AsyncSession = Depends(get_session),
) -> list[Task]:
    statement = (
        select(Task)
        .where(
            Task.organisation_id == context.organisation_id,
            Task.workspace_id == context.workspace_id,
        )
        .order_by(Task.created_at.desc())
        .limit(limit)
    )
    if task_status:
        statement = statement.where(Task.status == task_status)
    return list((await session.scalars(statement)).all())


@router.patch("/tasks/{task_id}", response_model=TaskRead)
async def update_task(
    task_id: UUID,
    payload: TaskUpdate,
    context: RequestContext = Depends(require_permission("task.assign")),
    session: AsyncSession = Depends(get_session),
) -> Task:
    task = await session.scalar(
        select(Task).where(
            Task.id == task_id,
            Task.organisation_id == context.organisation_id,
            Task.workspace_id == context.workspace_id,
        )
    )
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")

    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        return task
    if "status" in changes and changes["status"] is None:
        raise HTTPException(status_code=422, detail="Task status cannot be null.")

    transitions = {
        "planned": {"queued", "cancelled"},
        "queued": {"in_progress", "blocked", "cancelled"},
        "in_progress": {"blocked", "completed", "cancelled"},
        "blocked": {"queued", "in_progress", "cancelled"},
        "completed": set(),
        "cancelled": set(),
    }
    next_status = changes.get("status")
    if next_status and next_status != task.status and next_status not in transitions[task.status]:
        raise HTTPException(
            status_code=409,
            detail=f"Task cannot move from {task.status} to {next_status}.",
        )

    if "assigned_user_id" in changes and changes["assigned_user_id"]:
        membership = await session.scalar(
            select(WorkspaceMembership).where(
                WorkspaceMembership.workspace_id == context.workspace_id,
                WorkspaceMembership.user_id == changes["assigned_user_id"],
                WorkspaceMembership.status == "active",
            )
        )
        if membership is None:
            raise HTTPException(status_code=422, detail="The selected user is not an active workspace member.")
        changes["assigned_agent_id"] = None
    if "assigned_agent_id" in changes and changes["assigned_agent_id"]:
        agent = await session.scalar(
            select(Agent).where(
                Agent.id == changes["assigned_agent_id"],
                Agent.organisation_id == context.organisation_id,
                Agent.workspace_id == context.workspace_id,
                Agent.status == "active",
            )
        )
        if agent is None or agent.execution_mode != "advisory" or agent.tool_grants:
            raise HTTPException(status_code=422, detail="Agent assignment is not available.")
        changes["assigned_user_id"] = None

    for field, value in changes.items():
        setattr(task, field, value)
    await record_event(
        session,
        context,
        event_type="task.updated",
        resource_type="task",
        resource_id=task.id,
        metadata={"fields": sorted(changes)},
    )
    await session.flush()
    await session.refresh(task)
    await session.commit()
    return task
