import io
import json
import sys

from pentagon_simulation_poc import worker_child


def run_child(monkeypatch, request: dict[str, object]) -> tuple[int, dict[str, object]]:
    stdin = io.StringIO(json.dumps(request))
    stdout = io.StringIO()
    monkeypatch.setattr(sys, "stdin", stdin)
    monkeypatch.setattr(sys, "stdout", stdout)

    code = worker_child.main()
    return code, json.loads(stdout.getvalue())


def test_worker_child_runs_bounded_synthetic_trade_model(monkeypatch) -> None:
    code, envelope = run_child(
        monkeypatch,
        {"scenario": "trade", "steps": 2, "seed": 7},
    )

    assert code == 0
    assert envelope["ok"] is True
    result = envelope["result"]
    assert isinstance(result, dict)
    assert result["scenario_id"] == "trade"
    assert result["execution"]["seed"] == 7
    assert result["execution"]["steps"] == 2
    assert result["assumptions"]["data_type"] == "synthetic"
    assert len(result["history"]) == 3


def test_worker_child_returns_generic_error_for_invalid_input(monkeypatch) -> None:
    code, envelope = run_child(
        monkeypatch,
        {"scenario": "unknown", "steps": 2, "seed": 7},
    )

    assert code == 1
    assert envelope == {
        "ok": False,
        "error_code": "simulation_execution_failed",
    }


def test_worker_child_rejects_boolean_steps(monkeypatch) -> None:
    code, envelope = run_child(
        monkeypatch,
        {"scenario": "trade", "steps": True, "seed": 7},
    )

    assert code == 1
    assert envelope["ok"] is False
