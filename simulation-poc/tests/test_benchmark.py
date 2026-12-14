from __future__ import annotations

from pentagon_simulation_poc.benchmark import run_benchmark


def test_benchmark_returns_scale_measurements() -> None:
    result = run_benchmark(agent_counts=(5, 10), steps=2)

    assert result["engine"]["name"] == "Mesa"
    assert [item["agent_count"] for item in result["measurements"]] == [5, 10]
    assert all(item["agent_steps"] > 0 for item in result["measurements"])
    assert all(item["python_heap_peak_bytes"] > 0 for item in result["measurements"])
