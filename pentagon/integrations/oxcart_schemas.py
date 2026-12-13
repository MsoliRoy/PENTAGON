from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class OxcartConnectionStatusRead(BaseModel):
    state: Literal["not_configured", "credentials_configured"]
    access_mode: Literal["read_only"] = "read_only"
    note: str


class OxcartOverviewRead(BaseModel):
    model_config = ConfigDict(extra="ignore")

    source: Literal["oxcart"] = "oxcart"
    generated_at: datetime
    projects_total: int = Field(ge=0)
    projects_by_status: dict[str, int]
    work_items_total: int = Field(ge=0)
    work_items_by_status: dict[str, int]
    work_items_by_priority: dict[str, int]


class OxcartProjectRead(BaseModel):
    id: UUID
    name: str = Field(max_length=300)
    status: str = Field(max_length=80)
    priority: str = Field(max_length=80)
    created_at: datetime
    updated_at: datetime


class OxcartWorkItemRead(BaseModel):
    id: UUID
    title: str = Field(max_length=500)
    work_type: str = Field(max_length=100)
    status: str = Field(max_length=80)
    priority: str = Field(max_length=80)
    project_id: UUID | None
    created_at: datetime


class OxcartEvidenceRead(BaseModel):
    source: Literal["oxcart"] = "oxcart"
    retrieved_at: datetime
    overview: OxcartOverviewRead
    projects: list[OxcartProjectRead] = Field(max_length=50)
    work_items: list[OxcartWorkItemRead] = Field(max_length=50)
