from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class GitHubConnectionStatusRead(BaseModel):
    state: Literal["not_configured", "credentials_configured"]
    access_mode: Literal["read_only"] = "read_only"
    repositories: list[str]
    note: str


class GitHubPullRequestRead(BaseModel):
    number: int = Field(ge=1)
    title: str = Field(max_length=512)
    state: Literal["open", "closed"]
    draft: bool
    merged: bool
    head_branch: str = Field(max_length=255)
    base_branch: str = Field(max_length=255)
    created_at: datetime
    updated_at: datetime
    url: str


class GitHubPullRequestsRead(BaseModel):
    source: Literal["github"] = "github"
    repository: str
    retrieved_at: datetime
    items: list[GitHubPullRequestRead]


class GitHubWorkflowRunRead(BaseModel):
    id: int = Field(ge=1)
    name: str = Field(max_length=200)
    event: str = Field(max_length=80)
    status: str = Field(max_length=80)
    conclusion: str | None = Field(default=None, max_length=80)
    branch: str = Field(max_length=255)
    created_at: datetime
    updated_at: datetime
    url: str


class GitHubWorkflowRunsRead(BaseModel):
    source: Literal["github"] = "github"
    repository: str
    retrieved_at: datetime
    items: list[GitHubWorkflowRunRead]
