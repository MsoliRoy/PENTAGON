from uuid import uuid4

import pytest
from fastapi import HTTPException

from pentagon.core.config import settings
from pentagon.core.request_context import RequestContext
from pentagon.integrations.router import _require_github_workspace


def _context(workspace_id):
    return RequestContext(
        user_id=uuid4(),
        organisation_id=uuid4(),
        workspace_id=workspace_id,
        organisation_role="owner",
        workspace_role="owner",
        correlation_id="test-correlation",
        permissions=frozenset({"integration.github.read"}),
    )


def test_github_connector_is_bound_to_approved_workspace(monkeypatch: pytest.MonkeyPatch) -> None:
    approved_workspace = uuid4()
    monkeypatch.setattr(settings, "pentagon_github_workspace_id", approved_workspace)

    _require_github_workspace(_context(approved_workspace))

    with pytest.raises(HTTPException) as denied:
        _require_github_workspace(_context(uuid4()))

    assert denied.value.status_code == 404
