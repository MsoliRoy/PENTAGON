from __future__ import annotations

import pytest

from pentagon_simulation_poc.trade import (
    DEFAULT_TRADE_ACTORS,
    TradeActorSpec,
    TradeCorridorModel,
)


def run_trade(seed: int = 17, steps: int = 8) -> list[dict[str, float | int]]:
    model = TradeCorridorModel(seed=seed)
    for _ in range(steps):
        model.step()
    return model.datacollector.get_model_vars_dataframe().to_dict(orient="records")


def test_delivery_never_exceeds_effective_capacity() -> None:
    model = TradeCorridorModel(
        actor_specs=DEFAULT_TRADE_ACTORS,
        primary_capacity_units_per_day=55,
        alternate_capacity_units_per_day=10,
    )
    model.step()

    assert model.total_delivered_units <= model.effective_capacity_units + 1e-9
    assert model.total_delivered_units == pytest.approx(model.effective_capacity_units)


def test_inventory_never_becomes_negative() -> None:
    model = TradeCorridorModel(
        actor_specs=(
            TradeActorSpec("a", "importer", 100, 0, 5),
            TradeActorSpec("b", "manufacturer", 80, 3, 7),
        ),
        primary_capacity_units_per_day=20,
        alternate_capacity_units_per_day=0,
    )
    for _ in range(10):
        model.step()

    assert all(actor.inventory_units >= 0 for actor in model.agents)
    assert all(actor.shortage_units >= 0 for actor in model.agents)


def test_fixed_seed_run_is_repeatable() -> None:
    first = run_trade(seed=17)
    second = run_trade(seed=17)
    assert first == second


def test_capacity_intervention_is_versioned_and_bounded() -> None:
    model = TradeCorridorModel()
    version = model.apply_intervention("primary_capacity_factor", 0.5)

    assert version == 2
    assert model.world_version == 2
    assert model.interventions[-1]["value"] == pytest.approx(0.5)

    with pytest.raises(ValueError):
        model.apply_intervention("primary_capacity_factor", 1.5)


def test_unknown_intervention_is_rejected() -> None:
    model = TradeCorridorModel()
    with pytest.raises(ValueError):
        model.apply_intervention("execute_real_world_order", 1)


def test_invalid_actor_inputs_are_rejected() -> None:
    with pytest.raises(ValueError):
        TradeActorSpec("bad", "importer", 0, 10, 5)
