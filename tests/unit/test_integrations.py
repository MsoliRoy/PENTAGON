from uuid import uuid4

import pytest
from pydantic import ValidationError

from pentagon.core.request_context import RequestContext
from pentagon.identity.models import Organisation, User, Workspace
from pentagon.integrations.schemas import IntegrationRegister
from pentagon.integrations.service import (
    IntegrationAlreadyRegistered,
    list_integration_catalog,
    register_integration_plan,
)


async def make_context(db_session) -> RequestContext:
    suffix = uuid4().hex
    user = User(
        email=f"integration-{suffix}@example.test",
        display_name="Integration Owner",
        password_hash="not-used-in-this-test",
    )
    organisation = Organisation(
        kind="company",
        legal_name="Integration Test Organisation",
        slug=f"integration-{suffix}",
    )
    db_session.add_all([user, organisation])
    await db_session.flush()
    workspace = Workspace(
        organisation_id=organisation.id,
        name="Integration Test Workspace",
        slug=f"workspace-{suffix}",
    )
    db_session.add(workspace)
    await db_session.flush()
    return RequestContext(
        user_id=user.id,
        organisation_id=organisation.id,
        workspace_id=workspace.id,
        organisation_role="owner",
        workspace_role="owner",
        correlation_id="test-correlation-id",
        permissions=frozenset({"integration.read", "integration.manage"}),
    )


@pytest.mark.asyncio
async def test_catalog_is_workspace_scoped_and_registration_is_only_planned(db_session) -> None:
    context = await make_context(db_session)
    before = await list_integration_catalog(db_session, context)
    assert len(before) == 10
    assert all(not item.registered for item in before)

    record = await register_integration_plan(db_session, context, "oxcart")
    await db_session.commit()

    after = await list_integration_catalog(db_session, context)
    oxcart = next(item for item in after if item.system_key == "oxcart")
    assert oxcart.registered is True
    assert oxcart.registration_status == "planned"
    assert record.status == "planned"
    assert oxcart.target_access_mode == "read_only"


@pytest.mark.asyncio
async def test_duplicate_registration_is_rejected(db_session) -> None:
    context = await make_context(db_session)
    await register_integration_plan(db_session, context, "github")
    await db_session.flush()

    with pytest.raises(IntegrationAlreadyRegistered):
        await register_integration_plan(db_session, context, "github")


def test_unknown_integration_key_is_rejected() -> None:
    with pytest.raises(ValidationError):
        IntegrationRegister.model_validate({"system_key": "unknown-system"})
