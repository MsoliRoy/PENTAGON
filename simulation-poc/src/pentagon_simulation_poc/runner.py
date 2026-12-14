"""Command-line runner for the isolated simulation proof of concept."""

from __future__ import annotations

import argparse
import json
import sys
from importlib.metadata import version
from pathlib import Path
from typing import Any

from pentagon_simulation_poc.investment import default_investment_model
from pentagon_simulation_poc.trade import default_trade_model


MAX_STEPS = 1_000


def _history(model: Any) -> list[dict[str, Any]]:
    frame = model.datacollector.get_model_vars_dataframe()
    rows = frame.to_dict(orient="records")
    safe_rows: list[dict[str, Any]] = []
    for row in rows:
        safe_rows.append(
            {
                key: value.item() if hasattr(value, "item") else value
                for key, value in row.items()
            }
        )
    return safe_rows


def run_scenario(scenario: str, steps: int, seed: int) -> dict[str, Any]:
    if not 1 <= steps <= MAX_STEPS:
        raise ValueError(f"steps must be between 1 and {MAX_STEPS}")

    if scenario == "trade":
        model = default_trade_model(seed=seed)
        time_unit = "synthetic operating day"
        assumptions = {
            "data_type": "synthetic",
            "actor_count": len(model.agents),
            "primary_capacity_units_per_day": model.primary_capacity_units_per_day,
            "alternate_capacity_units_per_day": model.alternate_capacity_units_per_day,
            "initial_primary_capacity_factor": model.primary_capacity_factor,
            "initial_alternate_capacity_factor": model.alternate_capacity_factor,
            "initial_fuel_cost_multiplier": model.fuel_cost_multiplier,
        }
    elif scenario == "tax-investment":
        model = default_investment_model(seed=seed)
        time_unit = "synthetic financial year"
        assumptions = {
            "data_type": "synthetic",
            "investor_count": len(model.agents),
            "asset_classes": sorted(model.asset_map),
            "capital_gains_tax_rate": model.capital_gains_tax_rate,
            "dividend_withholding_rate": model.dividend_withholding_rate,
            "transaction_tax_rate": model.transaction_tax_rate,
            "fx_shock_pct": model.fx_shock_pct,
            "funding_rate": model.funding_rate,
        }
    else:
        raise ValueError(f"unknown scenario: {scenario}")

    for _ in range(steps):
        model.step()

    return {
        "schema_version": "1.0",
        "scenario_id": scenario,
        "engine": {
            "name": "Mesa",
            "version": version("mesa"),
            "worker_version": "0.1.0",
        },
        "execution": {
            "seed": seed,
            "steps": steps,
            "time_unit": time_unit,
            "status": "completed",
        },
        "assumptions": assumptions,
        "interventions": list(model.interventions),
        "history": _history(model),
        "final_metrics": model.final_metrics(),
        "limitations": [
            "All actors, capital values, capacities, returns, tax rates and shocks are synthetic assumptions.",
            "This result is a simulated scenario, not an observed event or validated forecast.",
            "The tax model is not jurisdiction-specific tax computation or legal advice.",
            "No external intelligence, client records, live APIs or LLM inference are used.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Run a deterministic synthetic PENTAGON simulation POC."
    )
    parser.add_argument(
        "--scenario",
        required=True,
        choices=("trade", "tax-investment"),
    )
    parser.add_argument("--steps", type=int, default=12)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args(argv)

    try:
        result = run_scenario(args.scenario, args.steps, args.seed)
    except (ValueError, RuntimeError) as exc:
        parser.error(str(exc))

    rendered = json.dumps(result, indent=2, sort_keys=True, allow_nan=False)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + "\n", encoding="utf-8")
    else:
        sys.stdout.write(rendered + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
