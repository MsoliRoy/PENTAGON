from dataclasses import dataclass
from typing import Literal

SystemKey = Literal[
    "oxcart",
    "github",
    "roy_ai",
    "eva",
    "orbit",
    "hanawi",
    "ai_hedge_fund",
    "trading",
    "ussd",
    "cloud",
]


@dataclass(frozen=True, slots=True)
class IntegrationDefinition:
    system_key: SystemKey
    display_name: str
    summary: str
    data_classification: str
    readiness_state: str
    readiness_note: str


INTEGRATION_CATALOG: tuple[IntegrationDefinition, ...] = (
    IntegrationDefinition(
        "oxcart",
        "OXCART Operating Platform",
        "Read approved operational and engineering delivery metadata without replacing OXCART as its system of record.",
        "internal",
        "credentials_required",
        "The OXCART tenant-bound service identity and PENTAGON workspace-bound client are implemented on draft branches. Provision the service client and secret, then complete staging acceptance before live reads are enabled.",
    ),
    IntegrationDefinition(
        "github",
        "GitHub",
        "Read repository, pull-request, release and CI delivery evidence using a repository-scoped identity.",
        "internal",
        "credentials_required",
        "The server-side read-only GitHub App connector is implemented. Configure its App identity, installation and explicit repository allowlist before live reads are available.",
    ),
    IntegrationDefinition(
        "roy_ai",
        "Roy AI Platform",
        "Shared inference boundary for approved model capabilities; products must not bypass this platform.",
        "restricted",
        "quality_gate_blocked",
        "PENTAGON has no enabled capability allowlist. The current legacy model route is not quality-qualified for strict reasoning.",
    ),
    IntegrationDefinition(
        "eva",
        "EVA Wealth OS",
        "Highly restricted family, legal-entity, portfolio, tax, succession and wealth-administration information.",
        "highly_restricted",
        "canonical_contract_pending",
        "The canonical runtime and API contract must be reconciled before household- or entity-scoped access is considered.",
    ),
    IntegrationDefinition(
        "orbit",
        "ORBIT Geospatial Intelligence",
        "Consume only validated, provenance-backed observations and reviewed event states.",
        "restricted",
        "awaiting_identity",
        "The integration contract exists, but service identities and least-privilege grants are not provisioned.",
    ),
    IntegrationDefinition(
        "hanawi",
        "HANAWI",
        "Education operations with child-specific privacy, consent and access controls.",
        "sensitive",
        "not_started",
        "No connection is scheduled until the child-data purpose, lawful basis and tenant boundary are approved.",
    ),
    IntegrationDefinition(
        "ai_hedge_fund",
        "AI Hedge Fund Platform",
        "Segregated investment research, positions, risk and investor information.",
        "restricted",
        "not_started",
        "Requires a separately approved investment-data contract and regulatory-control review.",
    ),
    IntegrationDefinition(
        "trading",
        "OXCART AI Trading Agent",
        "Trading research and execution state with strict simulation/live separation and pre-trade controls.",
        "restricted",
        "not_started",
        "No live trading command path is permitted through this registry.",
    ),
    IntegrationDefinition(
        "ussd",
        "USSD Platform",
        "Telecom session, subscriber and transaction metadata with minimised access and retention.",
        "sensitive",
        "not_started",
        "Requires a defined subscriber-data purpose, service identity and retention boundary.",
    ),
    IntegrationDefinition(
        "cloud",
        "OXCART Cloud / Hosting",
        "Tenant infrastructure posture and service-health metadata, excluding infrastructure secrets.",
        "restricted",
        "not_started",
        "Requires a separate infrastructure identity and a secrets-safe operational contract.",
    ),
)

INTEGRATIONS_BY_KEY = {item.system_key: item for item in INTEGRATION_CATALOG}
