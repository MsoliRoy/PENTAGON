from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator


Priority = Literal["low", "normal", "high", "critical"]
ObjectiveStatus = Literal["draft", "active", "on_hold", "completed", "cancelled"]
TaskStatus = Literal[
    "planned", "queued", "in_progress", "blocked", "completed", "cancelled"
]
AgentStatus = Literal["draft", "active", "paused", "retired"]


class ObjectiveCreate(BaseModel):
    title: str = Field(min_length=3, max_length=240)
    description: str | None = Field(default=None, max_length=10000)
    priority: Priority = "normal"
    due_at: datetime | None = None


class ObjectiveUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=3, max_length=240)
    description: str | None = Field(default=None, max_length=10000)
    priority: Priority | None = None
    status: ObjectiveStatus | None = None
    due_at: datetime | None = None


class ObjectiveRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organisation_id: UUID
    workspace_id: UUID
    created_by: UUID
    title: str
    description: str | None
    status: str
    priority: str
    due_at: datetime | None
    created_at: datetime
    updated_at: datetime


class TaskCreate(BaseModel):
    title: str = Field(min_length=3, max_length=240)
    description: str | None = Field(default=None, max_length=10000)
    priority: Priority = "normal"
    assigned_user_id: UUID | None = None
    assigned_agent_id: UUID | None = None
    position: int = Field(default=0, ge=0, le=10000)
    due_at: datetime | None = None

    @model_validator(mode="after")
    def only_one_assignee(self) -> "TaskCreate":
        if self.assigned_user_id and self.assigned_agent_id:
            raise ValueError("A task can be assigned to a person or an agent, not both.")
        return self


class TaskUpdate(BaseModel):
    status: TaskStatus | None = None
    assigned_user_id: UUID | None = None
    assigned_agent_id: UUID | None = None
    position: int | None = Field(default=None, ge=0, le=10000)

    @model_validator(mode="after")
    def only_one_assignee(self) -> "TaskUpdate":
        if self.assigned_user_id and self.assigned_agent_id:
            raise ValueError("A task can be assigned to a person or an agent, not both.")
        return self


class TaskRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organisation_id: UUID
    workspace_id: UUID
    objective_id: UUID
    created_by: UUID
    assigned_user_id: UUID | None
    assigned_agent_id: UUID | None
    title: str
    description: str | None
    status: str
    priority: str
    position: int
    dependencies: list[str]
    due_at: datetime | None
    created_at: datetime
    updated_at: datetime


class AgentCreate(BaseModel):
    agent_key: str = Field(min_length=3, max_length=80, pattern=r"^[a-z][a-z0-9-]*$")
    name: str = Field(min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=10000)
    version: str = Field(default="0.1.0", min_length=1, max_length=40)
    capabilities: list[str] = Field(min_length=1, max_length=30)
    requested_tools: list[str] = Field(default_factory=list, max_length=30)


class AgentUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    description: str | None = Field(default=None, max_length=10000)
    version: str | None = Field(default=None, min_length=1, max_length=40)
    status: AgentStatus | None = None
    capabilities: list[str] | None = Field(default=None, min_length=1, max_length=30)
    requested_tools: list[str] | None = Field(default=None, max_length=30)


class AgentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organisation_id: UUID
    workspace_id: UUID
    created_by: UUID
    agent_key: str
    name: str
    description: str | None
    version: str
    status: str
    execution_mode: str
    capabilities: list[str]
    requested_tools: list[str]
    tool_grants: list[str]
    created_at: datetime
    updated_at: datetime
