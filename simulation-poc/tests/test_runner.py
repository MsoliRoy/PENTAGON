from __future__ import annotations

import pytest

from pentagon_simulation_poc.runner import run_scenario


@pytest.mark.parametrize("scenario", ["trade", "tax-investment"])
def test_runner_returns_traceable_simulation_envelope(scenario: str) -> None:
    result = run_scenario(scenario, steps=3, seed=123)

    assert result["schema_version"] == "1.0"
    assert result["scenario_id"] == scenario
    assert result["engine"]["name"] == "Mesa"
    assert result["engine"]["version"] == "3.5.4"
    assert result["execution"]["status"] == "completed"
    assert result["execution"]["seed"] == 123
    assert len(result["history"]) == 4  # initial state plus three steps
    assert result["limitations"]


def test_runner_rejects_excessive_step_count() -> None:
    with pytest.raises(ValueError):
        run_scenario("trade", steps=1001, seed=1)
