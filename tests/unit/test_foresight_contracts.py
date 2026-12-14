from copy import deepcopy
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from pentagon.foresight.models import SimulationRun
from pentagon.foresight.schemas import (
    ScenarioVersionCreate,
    SimulationRunCreate,
    SimulationWorkerCredentialCreate,
)
from pentagon.foresight.service import digest_json, validate_result_for_run
from pentagon.runtime.schemas import WorkerPrincipal


def make_run(**overrides: object) -> SimpleNamespace:
    values: dict[str, object] = {
        "scenario_type": "trade",
        "seed": 42,
        "steps": 2,
        "manifest_hash": "a" * 64,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def make_result(**overrides: object) -> dict[str, object]:
    result: dict[str, object] = {
        "schema_version": "1.0",
        "scenario_id": "trade",
        "engine": {"name": "Mesa", "version": "3.5.4", "worker_version": "0.1.0"},
        "execution": {
            "seed": 42,
            "steps": 2,
            "time_unit": "synthetic operating day",
            "status": "completed",
        },
        "assumptions": {"data_type": "synthetic"},
        "interventions": [],
        "history": [{"step": 0}, {"step": 1}, {"step": 2}],
        "final_metrics": {"total_shortage_units": 0.0},
        "limitations": ["Synthetic assumptions; not a validated forecast."],
    }
    result.update(overrides)
    return result


def test_simulation_run_allows_approval_link_to_be_attached_after_initial_flush() -> None:
    assert SimulationRun.__table__.c.approval_request_id.nullable is True


def test_scenario_version_accepts_only_builtin_default_configuration() -> None:
    version = ScenarioVersionCreate(scenario_type="trade")
    assert version.specification == {}

    with pytest.raises(ValidationError):
        ScenarioVersionCreate(
            scenario_type="trade",
            specification={"primary_capacity_units_per_day": 100},
        )


def test_scenario_version_rejects_secret_like_fields() -> None:
    with pytest.raises(ValidationError):
        ScenarioVersionCreate(
            scenario_type="trade",
            specification={"api_token": "not-allowed"},
        )


def test_run_request_bounds_steps_and_idempotency_key() -> None:
    valid = SimulationRunCreate(
        scenario_version_id="6f1df2dd-f9c8-4c4c-a9e5-bb8257c6bca2",
        idempotency_key="scenario-run-001",
        seed=123,
        steps=1000,
    )
    assert valid.steps == 1000

    with pytest.raises(ValidationError):
        SimulationRunCreate(
            scenario_version_id="6f1df2dd-f9c8-4c4c-a9e5-bb8257c6bca2",
            idempotency_key="scenario-run-002",
            steps=1001,
        )

    with pytest.raises(ValidationError):
        SimulationRunCreate(
            scenario_version_id="6f1df2dd-f9c8-4c4c-a9e5-bb8257c6bca2",
            idempotency_key="short",
        )


def test_simulation_worker_credential_name_is_bounded() -> None:
    credential = SimulationWorkerCredentialCreate(name="Mesa worker 01")
    assert credential.name == "Mesa worker 01"

    with pytest.raises(ValidationError):
        SimulationWorkerCredentialCreate(name="x")


def test_worker_principal_requires_supported_execution_class() -> None:
    principal = WorkerPrincipal(
        credential_id="6f1df2dd-f9c8-4c4c-a9e5-bb8257c6bca2",
        organisation_id="d8ea93c8-3d54-453a-9f77-c40a357937e8",
        workspace_id="39ed9b87-9089-461a-9f76-32987c0c9970",
        worker_kind="simulation",
    )
    assert principal.worker_kind == "simulation"

    with pytest.raises(ValidationError):
        WorkerPrincipal(
            credential_id="6f1df2dd-f9c8-4c4c-a9e5-bb8257c6bca2",
            organisation_id="d8ea93c8-3d54-453a-9f77-c40a357937e8",
            workspace_id="39ed9b87-9089-461a-9f76-32987c0c9970",
            worker_kind="unknown",
        )


def test_result_acceptance_hashes_a_complete_matching_envelope() -> None:
    payload = make_result()
    result_hash = validate_result_for_run(make_run(), payload)
    assert len(result_hash) == 64
    assert result_hash == digest_json(payload)


@pytest.mark.parametrize(
    "change",
    [
        {"scenario_id": "tax-investment"},
        {"execution": {"seed": 43, "steps": 2, "status": "completed"}},
        {"execution": {"seed": 42, "steps": 2, "status": "running"}},
        {"assumptions": {"data_type": "observed"}},
        {"history": [{"step": 0}]},
        {"limitations": []},
    ],
)
def test_result_acceptance_rejects_manifest_or_evidence_mismatch(
    change: dict[str, object],
) -> None:
    payload = make_result()
    payload.update(change)
    with pytest.raises(ValueError):
        validate_result_for_run(make_run(), payload)


def test_result_acceptance_rejects_oversized_payload() -> None:
    payload = make_result(extra="x" * (512 * 1024))
    with pytest.raises(ValueError, match="512 KiB"):
        validate_result_for_run(make_run(), payload)


def test_result_acceptance_does_not_mutate_worker_payload() -> None:
    payload = make_result()
    original = deepcopy(payload)
    validate_result_for_run(make_run(), payload)
    assert payload == original
