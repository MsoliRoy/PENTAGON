from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field


class RequestContext(BaseModel):
    model_config = ConfigDict(frozen=True)

    user_id: UUID
    organisation_id: UUID
    workspace_id: UUID
    organisation_role: str
    workspace_role: str
    correlation_id: UUID = Field(default_factory=uuid4)
    permissions: frozenset[str]
