"""Small reproducible Mesa throughput and Python-heap benchmark."""

from __future__ import annotations

import argparse
import json
import time
import tracemalloc
from importlib.metadata import version
from pathlib import Path
from typing import Any

from pentagon_simulation_poc.trade import TradeActorSpec, TradeCorridorModel


def run_benchmark(
    agent_counts: tuple[int, ...] = (10, 100, 500),
    steps: int = 100,
) -> dict[str, Any]:
    if not agent_counts or any(count <= 0 or count > 5_000 for count in agent_counts):
        raise ValueError("agent_counts must be between 1 and 5,000")
    if steps <= 0 or steps > 1_000:
        raise ValueError("steps must be between 1 and 1,000")

    measurements: list[dict[str, Any]] = []
    for agent_count in agent_counts:
        specs = tuple(
            TradeActorSpec(
                actor_id=f"synthetic-actor-{index:05d}",
                actor_type=("importer", "manufacturer", "distributor")[index % 3],
                daily_demand_units=float(2 + index % 15),
                opening_inventory_units=float(10 + index % 8),
                base_logistics_cost_usd_per_unit=float(10 + index % 5),
            )
            for index in range(agent_count)
        )
        total_demand = sum(spec.daily_demand_units for spec in specs)

        tracemalloc.start()
        construction_start = time.perf_counter()
        model = TradeCorridorModel(
            actor_specs=specs,
            primary_capacity_units_per_day=total_demand * 0.65,
            alternate_capacity_units_per_day=total_demand * 0.10,
            seed=42,
        )
        construction_seconds = time.perf_counter() - construction_start

        run_start = time.perf_counter()
        for _ in range(steps):
            model.step()
        run_seconds = time.perf_counter() - run_start
        _, peak_heap_bytes = tracemalloc.get_traced_memory()
        tracemalloc.stop()

        agent_steps = agent_count * steps
        measurements.append(
            {
                "agent_count": agent_count,
                "steps": steps,
                "agent_steps": agent_steps,
                "construction_seconds": construction_seconds,
                "run_seconds": run_seconds,
                "agent_steps_per_second": (
                    agent_steps / run_seconds if run_seconds > 0 else None
                ),
                "python_heap_peak_bytes": peak_heap_bytes,
                "final_metrics": model.final_metrics(),
            }
        )

    return {
        "schema_version": "1.0",
        "benchmark": "mesa_trade_corridor_synthetic",
        "engine": {"name": "Mesa", "version": version("mesa")},
        "measurement_environment": {
            "python_version": __import__("platform").python_version(),
            "platform": __import__("platform").platform(),
            "memory_metric": (
                "tracemalloc Python allocation peak; excludes some native allocations"
            ),
        },
        "seed": 42,
        "measurements": measurements,
        "limitations": [
            "CI-host measurements are directional and not deployment capacity guarantees.",
            "The benchmark uses synthetic deterministic actors and no LLM inference.",
            "Python heap peak is not total process RSS or container memory.",
            "No network, database, object-storage or provider integration is measured.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--steps", type=int, default=100)
    parser.add_argument(
        "--agent-counts", type=int, nargs="+", default=[10, 100, 500]
    )
    parser.add_argument(
        "--output", type=Path, default=Path("artifacts/mesa-benchmark.json")
    )
    args = parser.parse_args(argv)

    try:
        result = run_benchmark(tuple(args.agent_counts), args.steps)
    except ValueError as exc:
        parser.error(str(exc))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    print(args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
