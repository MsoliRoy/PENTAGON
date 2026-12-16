from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from pentagon.integrations.catalog import SystemKey


class IntegrationRegister(BaseModel):
    system_key: SystemKey


class IntegrationCatalogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    system_key: SystemKey
    display_name: str
    summary: str
    data_classification: str
    target_access_mode: Literal["read_only"] = "read_only"
    readiness_state: str
    readiness_note: str
    registered: bool
    registration_status: str | None
    registered_at: datetime | None


class IntegrationRegistrationRead(BaseModel):
    id: UUID
    system_key: SystemKey
    status: Literal["planned", "suspended"]
    created_at: datetime
