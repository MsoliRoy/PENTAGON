"""Synthetic East African trade-corridor disruption model.

The model is a transparent capacity-and-inventory stress test, not a calibrated
representation of any real corridor, port, border, company or trade flow.
"""

from __future__ import annotations

from dataclasses import dataclass
from math import isfinite
from typing import Final

from mesa import Agent, DataCollector, Model


def _finite_number(name: str, value: float) -> float:
    number = float(value)
    if not isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def _bounded(name: str, value: float, lower: float, upper: float) -> float:
    number = _finite_number(name, value)
    if not lower <= number <= upper:
        raise ValueError(f"{name} must be between {lower} and {upper}")
    return number


@dataclass(frozen=True, slots=True)
class TradeActorSpec:
    """Synthetic importer or logistics actor configuration."""

    actor_id: str
    actor_type: str
    daily_demand_units: float
    opening_inventory_units: float
    base_logistics_cost_usd_per_unit: float
    delay_cost_usd_per_unit_day: float = 0.25

    def __post_init__(self) -> None:
        if not self.actor_id.strip():
            raise ValueError("actor_id is required")
        if not self.actor_type.strip():
            raise ValueError("actor_type is required")
        if _finite_number("daily_demand_units", self.daily_demand_units) <= 0:
            raise ValueError("daily_demand_units must be positive")
        if _finite_number("opening_inventory_units", self.opening_inventory_units) < 0:
            raise ValueError("opening_inventory_units cannot be negative")
        if _finite_number("base_logistics_cost_usd_per_unit", self.base_logistics_cost_usd_per_unit) < 0:
            raise ValueError("base logistics cost cannot be negative")
        if _finite_number("delay_cost_usd_per_unit_day", self.delay_cost_usd_per_unit_day) < 0:
            raise ValueError("delay cost cannot be negative")


DEFAULT_TRADE_ACTORS: Final[tuple[TradeActorSpec, ...]] = (
    TradeActorSpec("importer_food_01", "food_importer", 42.0, 85.0, 18.0),
    TradeActorSpec("importer_fuel_01", "fuel_importer", 32.0, 55.0, 24.0),
    TradeActorSpec("manufacturer_01", "manufacturer", 28.0, 48.0, 15.0),
    TradeActorSpec("distributor_01", "regional_distributor", 18.0, 35.0, 12.0),
)


class TradeActor(Agent):
    """One synthetic trade participant with a simple inventory account."""

    def __init__(self, model: TradeCorridorModel, spec: TradeActorSpec) -> None:
        super().__init__(model)
        self.spec = spec
        self.inventory_units = float(spec.opening_inventory_units)
        self.delivery_units = 0.0
        self.shortage_units = 0.0
        self.logistics_cost_usd = 0.0

    def step(self) -> None:
        """Receive allocated replenishment, serve demand, and carry inventory."""
        shipment = self.spec.daily_demand_units * self.model.delivery_ratio
        available = self.inventory_units + shipment
        served = min(self.spec.daily_demand_units, available)

        self.delivery_units = shipment
        self.shortage_units = self.spec.daily_demand_units - served
        self.inventory_units = max(0.0, available - self.spec.daily_demand_units)

        unit_cost = (
            self.spec.base_logistics_cost_usd_per_unit
            * self.model.fuel_cost_multiplier
            + self.spec.delay_cost_usd_per_unit_day
            * self.model.transit_delay_days
        )
        self.logistics_cost_usd = shipment * unit_cost


class TradeCorridorModel(Model):
    """Deterministic corridor capacity, delay and inventory stress model.

    Each model step represents one synthetic operating day. Available capacity
    is allocated pro-rata to actor demand. Opening inventory buffers shortages.
    No stochastic behaviour or external data is used in this baseline.
    """

    INTERVENTION_BOUNDS: Final[dict[str, tuple[float, float]]] = {
        "primary_capacity_factor": (0.0, 1.0),
        "alternate_capacity_factor": (0.0, 1.0),
        "border_delay_add_days": (0.0, 30.0),
        "fuel_cost_multiplier": (0.1, 10.0),
    }

    def __init__(
        self,
        actor_specs: tuple[TradeActorSpec, ...] = DEFAULT_TRADE_ACTORS,
        *,
        primary_capacity_units_per_day: float = 80.0,
        alternate_capacity_units_per_day: float = 20.0,
        base_transit_delay_days: float = 2.0,
        capacity_delay_penalty_days: float = 4.0,
        seed: int = 42,
    ) -> None:
        if not actor_specs:
            raise ValueError("at least one trade actor is required")
        actor_ids = [spec.actor_id for spec in actor_specs]
        if len(actor_ids) != len(set(actor_ids)):
            raise ValueError("trade actor_id values must be unique")

        super().__init__(rng=seed)
        self.primary_capacity_units_per_day = _finite_number(
            "primary_capacity_units_per_day", primary_capacity_units_per_day
        )
        self.alternate_capacity_units_per_day = _finite_number(
            "alternate_capacity_units_per_day", alternate_capacity_units_per_day
        )
        if self.primary_capacity_units_per_day < 0 or self.alternate_capacity_units_per_day < 0:
            raise ValueError("route capacities cannot be negative")

        self.base_transit_delay_days = _bounded(
            "base_transit_delay_days", base_transit_delay_days, 0.0, 90.0
        )
        self.capacity_delay_penalty_days = _bounded(
            "capacity_delay_penalty_days", capacity_delay_penalty_days, 0.0, 90.0
        )

        self.primary_capacity_factor = 1.0
        self.alternate_capacity_factor = 1.0
        self.border_delay_add_days = 0.0
        self.fuel_cost_multiplier = 1.0
        self.world_version = 1
        self.interventions: list[dict[str, float | int | str]] = []

        self.effective_capacity_units = 0.0
        self.total_demand_units = sum(spec.daily_demand_units for spec in actor_specs)
        self.delivery_ratio = 0.0
        self.transit_delay_days = self.base_transit_delay_days
        self.total_delivered_units = 0.0
        self.total_shortage_units = 0.0
        self.total_inventory_units = 0.0
        self.total_logistics_cost_usd = 0.0

        for spec in actor_specs:
            TradeActor(self, spec)

        self.datacollector = DataCollector(
            model_reporters={
                "step": "steps",
                "world_version": "world_version",
                "effective_capacity_units": "effective_capacity_units",
                "total_demand_units": "total_demand_units",
                "total_delivered_units": "total_delivered_units",
                "total_shortage_units": "total_shortage_units",
                "total_inventory_units": "total_inventory_units",
                "transit_delay_days": "transit_delay_days",
                "total_logistics_cost_usd": "total_logistics_cost_usd",
            }
        )
        self.datacollector.collect(self)

    def apply_intervention(self, intervention_type: str, value: float) -> int:
        """Apply a versioned change to this simulation world only."""
        if intervention_type not in self.INTERVENTION_BOUNDS:
            raise ValueError(f"unsupported intervention: {intervention_type}")
        lower, upper = self.INTERVENTION_BOUNDS[intervention_type]
        validated = _bounded(intervention_type, value, lower, upper)
        setattr(self, intervention_type, validated)
        self.world_version += 1
        self.interventions.append(
            {
                "step": int(self.steps),
                "world_version": self.world_version,
                "type": intervention_type,
                "value": validated,
            }
        )
        return self.world_version

    def step(self) -> None:
        """Advance one operating day."""
        self.effective_capacity_units = (
            self.primary_capacity_units_per_day * self.primary_capacity_factor
            + self.alternate_capacity_units_per_day * self.alternate_capacity_factor
        )
        self.delivery_ratio = min(
            1.0,
            self.effective_capacity_units / self.total_demand_units,
        )
        self.transit_delay_days = (
            self.base_transit_delay_days
            + self.border_delay_add_days
            + (1.0 - self.primary_capacity_factor)
            * self.capacity_delay_penalty_days
        )

        self.agents.do("step")

        actors = tuple(self.agents)
        self.total_delivered_units = sum(actor.delivery_units for actor in actors)
        self.total_shortage_units = sum(actor.shortage_units for actor in actors)
        self.total_inventory_units = sum(actor.inventory_units for actor in actors)
        self.total_logistics_cost_usd = sum(
            actor.logistics_cost_usd for actor in actors
        )
        self.datacollector.collect(self)

    def final_metrics(self) -> dict[str, float | int]:
        """Return the last observed model-level metrics."""
        return {
            "step": int(self.steps),
            "world_version": int(self.world_version),
            "effective_capacity_units": self.effective_capacity_units,
            "total_demand_units": self.total_demand_units,
            "total_delivered_units": self.total_delivered_units,
            "total_shortage_units": self.total_shortage_units,
            "total_inventory_units": self.total_inventory_units,
            "transit_delay_days": self.transit_delay_days,
            "total_logistics_cost_usd": self.total_logistics_cost_usd,
        }


def default_trade_model(seed: int = 42) -> TradeCorridorModel:
    """Create the fully synthetic default trade-corridor benchmark."""
    return TradeCorridorModel(seed=seed)
