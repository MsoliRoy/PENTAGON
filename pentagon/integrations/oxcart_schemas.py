from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class _ReadModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class OxcartConnectionStatusRead(BaseModel):
    state: Literal["not_configured", "credentials_configured"]
    access_mode: Literal["read_only"] = "read_only"
    note: str


class OxcartOverviewRead(_ReadModel):
    source: Literal["oxcart"] = "oxcart"
    tenant_id: UUID
    organisation_id: UUID
    generated_at: datetime
    projects_total: int = Field(ge=0)
    projects_by_status: dict[str, int]
    work_items_total: int = Field(ge=0)
    work_items_by_status: dict[str, int]
    work_items_by_priority: dict[str, int]


class OxcartProjectRead(_ReadModel):
    id: UUID
    name: str = Field(min_length=1, max_length=200)
    status: str = Field(min_length=1, max_length=48)
    priority: str = Field(min_length=1, max_length=48)
    created_at: datetime
    updated_at: datetime


class OxcartWorkItemRead(_ReadModel):
    id: UUID
    title: str = Field(min_length=1, max_length=240)
    work_type: str = Field(min_length=1, max_length=64)
    status: str = Field(min_length=1, max_length=48)
    priority: str = Field(min_length=1, max_length=48)
    project_id: UUID | None
    created_at: datetime


class OxcartEvidenceRead(_ReadModel):
    source: Literal["oxcart"] = "oxcart"
    retrieved_at: datetime
    overview: OxcartOverviewRead
    projects: list[OxcartProjectRead] = Field(max_length=50)
    work_items: list[OxcartWorkItemRead] = Field(max_length=50)
