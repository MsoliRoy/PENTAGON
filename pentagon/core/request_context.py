from uuid import UUID

from pydantic import BaseModel, ConfigDict


class RequestContext(BaseModel):
    model_config = ConfigDict(frozen=True)

    user_id: UUID
    organisation_id: UUID
    workspace_id: UUID
    organisation_role: str
    workspace_role: str
    correlation_id: str
    permissions: frozenset[str]
