import re
from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

IntegrationCategory = Literal[
    "engineering",
    "family_office",
    "source_control",
    "model_provider",
    "other",
]
IntegrationStatus = Literal["draft", "active", "disabled"]

_SECRET_REFERENCE_PATTERN = re.compile(
    r"^(?:vault|aws-secretsmanager|gcp-secretmanager|azure-keyvault)://[A-Za-z0-9._-]+(?:/[A-Za-z0-9._-]+)*$"
)
_SERVICE_IDENTITY_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/@-]{1,159}$")


def _normalise_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


class IntegrationCreate(BaseModel):
    name: str = Field(min_length=2, max_length=160)
    provider_key: str = Field(min_length=3, max_length=80, pattern=r"^[a-z][a-z0-9-]*$")
    category: IntegrationCategory = "other"
    service_identity: str | None = Field(default=None, max_length=160)
    secret_reference: str | None = Field(default=None, max_length=240)
    notes: str = Field(default="", max_length=2000)

    @field_validator("name", "notes")
    @classmethod
    def strip_text(cls, value: str) -> str:
        return value.strip()

    @field_validator("service_identity")
    @classmethod
    def validate_service_identity(cls, value: str | None) -> str | None:
        cleaned = _normalise_optional(value)
        if cleaned is not None and not _SERVICE_IDENTITY_PATTERN.fullmatch(cleaned):
            raise ValueError("service_identity must be a scoped identifier, not a credential.")
        return cleaned

    @field_validator("secret_reference")
    @classmethod
    def validate_secret_reference(cls, value: str | None) -> str | None:
        cleaned = _normalise_optional(value)
        if cleaned is not None and not _SECRET_REFERENCE_PATTERN.fullmatch(cleaned):
            raise ValueError(
                "secret_reference must be a non-secret URI reference such as "
                "vault://integrations/github-readonly."
            )
        return cleaned


class IntegrationUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=160)
    category: IntegrationCategory | None = None
    service_identity: str | None = Field(default=None, max_length=160)
    secret_reference: str | None = Field(default=None, max_length=240)
    notes: str | None = Field(default=None, max_length=2000)
    status: IntegrationStatus | None = None

    @field_validator("name", "notes")
    @classmethod
    def strip_text(cls, value: str | None) -> str | None:
        return None if value is None else value.strip()

    @field_validator("service_identity")
    @classmethod
    def validate_service_identity(cls, value: str | None) -> str | None:
        cleaned = _normalise_optional(value)
        if cleaned is not None and not _SERVICE_IDENTITY_PATTERN.fullmatch(cleaned):
            raise ValueError("service_identity must be a scoped identifier, not a credential.")
        return cleaned

    @field_validator("secret_reference")
    @classmethod
    def validate_secret_reference(cls, value: str | None) -> str | None:
        cleaned = _normalise_optional(value)
        if cleaned is not None and not _SECRET_REFERENCE_PATTERN.fullmatch(cleaned):
            raise ValueError(
                "secret_reference must be a non-secret URI reference such as "
                "vault://integrations/github-readonly."
            )
        return cleaned


class IntegrationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    organisation_id: UUID
    workspace_id: UUID
    created_by: UUID
    name: str
    provider_key: str
    category: str
    service_identity: str | None
    secret_reference: str | None
    notes: str
    status: str
    created_at: datetime
    updated_at: datetime
