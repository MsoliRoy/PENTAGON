import pytest
from pydantic import ValidationError

from pentagon.integrations.schemas import IntegrationCreate, IntegrationUpdate


def test_integration_create_accepts_non_secret_uri_reference() -> None:
    payload = IntegrationCreate(
        name="GitHub read-only",
        provider_key="github-readonly",
        category="source_control",
        service_identity="svc:pentagon-github-readonly",
        secret_reference="vault://integrations/github-readonly",
    )
    assert payload.secret_reference == "vault://integrations/github-readonly"


@pytest.mark.parametrize(
    "secret_reference",
    [
        "ghp_thislookslikearawtoken1234567890",
        "Bearer eyJhbGciOiJIUzI1NiJ9.payload.signature",
        "https://user:password@example.test/token",
        "https://secrets.example.test/secret/path",
        "vault://integrations/",
    ],
)
def test_integration_create_rejects_raw_or_malformed_secret_references(secret_reference: str) -> None:
    with pytest.raises(ValidationError):
        IntegrationCreate(
            name="Unsafe integration",
            provider_key="unsafe-integration",
            secret_reference=secret_reference,
        )


@pytest.mark.parametrize(
    "service_identity",
    [
        "svc:identity with spaces",
        "!scope",
        "a" * 161,
    ],
)
def test_integration_create_rejects_malformed_service_identity(service_identity: str) -> None:
    with pytest.raises(ValidationError):
        IntegrationCreate(
            name="Unsafe integration",
            provider_key="unsafe-integration",
            service_identity=service_identity,
        )


def test_integration_update_normalises_blank_optional_values_to_none() -> None:
    payload = IntegrationUpdate(service_identity="  ", secret_reference="")
    assert payload.service_identity is None
    assert payload.secret_reference is None
