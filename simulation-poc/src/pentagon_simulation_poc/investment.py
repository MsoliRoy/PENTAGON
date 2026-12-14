"""Synthetic tax-policy and investment-allocation stress model.

Tax and return assumptions are illustrative parameters only. This model does
not encode the tax law of any jurisdiction and is not investment advice,
portfolio optimisation or a calibrated market forecast.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from math import isfinite
from typing import Final

from mesa import Agent, DataCollector, Model


def _number(name: str, value: float) -> float:
    number = float(value)
    if not isfinite(number):
        raise ValueError(f"{name} must be finite")
    return number


def _range(name: str, value: float, lower: float, upper: float) -> float:
    number = _number(name, value)
    if not lower <= number <= upper:
        raise ValueError(f"{name} must be between {lower} and {upper}")
    return number


@dataclass(frozen=True, slots=True)
class AssetAssumption:
    """Synthetic annual asset return, tax mix and risk/liquidity attributes."""

    asset_id: str
    annual_gross_return: float
    capital_gain_share: float
    income_share: float
    risk_score: float
    liquidity_score: float
    fx_sensitivity: float = 0.0
    funding_sensitivity: float = 0.0

    def __post_init__(self) -> None:
        if not self.asset_id.strip():
            raise ValueError("asset_id is required")
        _range("annual_gross_return", self.annual_gross_return, -0.9, 1.0)
        _range("capital_gain_share", self.capital_gain_share, 0.0, 1.0)
        _range("income_share", self.income_share, 0.0, 1.0)
        if self.capital_gain_share + self.income_share > 1.000001:
            raise ValueError("capital_gain_share + income_share cannot exceed 1")
        _range("risk_score", self.risk_score, 0.0, 1.0)
        _range("liquidity_score", self.liquidity_score, 0.0, 1.0)
        _range("fx_sensitivity", self.fx_sensitivity, -1.0, 1.0)
        _range("funding_sensitivity", self.funding_sensitivity, 0.0, 1.0)


@dataclass(frozen=True, slots=True)
class InvestorSpec:
    """Synthetic investor archetype; all capital values are fictional."""

    investor_id: str
    investor_type: str
    opening_capital_usd: float
    initial_weights: Mapping[str, float]
    risk_aversion: float
    liquidity_preference: float
    cash_minimum_weight: float = 0.05
    adjustment_speed: float = 0.2

    def __post_init__(self) -> None:
        if not self.investor_id.strip() or not self.investor_type.strip():
            raise ValueError("investor_id and investor_type are required")
        if _number("opening_capital_usd", self.opening_capital_usd) <= 0:
            raise ValueError("opening capital must be positive")
        _range("risk_aversion", self.risk_aversion, 0.0, 2.0)
        _range("liquidity_preference", self.liquidity_preference, 0.0, 1.0)
        _range("cash_minimum_weight", self.cash_minimum_weight, 0.0, 0.5)
        _range("adjustment_speed", self.adjustment_speed, 0.0, 1.0)
        weights = {key: _range(f"weight:{key}", value, 0.0, 1.0) for key, value in self.initial_weights.items()}
        if not weights or abs(sum(weights.values()) - 1.0) > 1e-8:
            raise ValueError("initial_weights must be non-empty and sum to 1")


DEFAULT_ASSETS: Final[tuple[AssetAssumption, ...]] = (
    AssetAssumption("listed_equity", 0.12, 0.55, 0.45, 0.70, 0.75, 0.30, 0.15),
    AssetAssumption("real_estate", 0.09, 0.70, 0.30, 0.65, 0.20, 0.05, 0.45),
    AssetAssumption("private_credit", 0.115, 0.10, 0.90, 0.35, 0.40, 0.10, 0.60),
    AssetAssumption("cash", 0.045, 0.00, 1.00, 0.05, 1.00, 0.00, 0.00),
)


DEFAULT_INVESTORS: Final[tuple[InvestorSpec, ...]] = (
    InvestorSpec(
        "pension_archetype",
        "institutional_pension",
        100_000_000.0,
        {"listed_equity": 0.25, "real_estate": 0.20, "private_credit": 0.40, "cash": 0.15},
        0.22,
        0.10,
        0.10,
        0.20,
    ),
    InvestorSpec(
        "family_office_archetype",
        "family_office",
        60_000_000.0,
        {"listed_equity": 0.30, "real_estate": 0.25, "private_credit": 0.30, "cash": 0.15},
        0.18,
        0.16,
        0.10,
        0.25,
    ),
    InvestorSpec(
        "bank_treasury_archetype",
        "bank_treasury",
        150_000_000.0,
        {"listed_equity": 0.10, "real_estate": 0.10, "private_credit": 0.35, "cash": 0.45},
        0.35,
        0.30,
        0.25,
        0.15,
    ),
    InvestorSpec(
        "property_developer_archetype",
        "property_developer",
        25_000_000.0,
        {"listed_equity": 0.10, "real_estate": 0.60, "private_credit": 0.15, "cash": 0.15},
        0.12,
        0.08,
        0.05,
        0.30,
    ),
)


class InvestorAgent(Agent):
    """Synthetic investor that adjusts a stylised portfolio over annual steps."""

    def __init__(
        self,
        model: TaxInvestmentModel,
        spec: InvestorSpec,
        asset_map: Mapping[str, AssetAssumption],
    ) -> None:
        super().__init__(model)
        self.spec = spec
        self.asset_map = asset_map
        self.capital_usd = float(spec.opening_capital_usd)
        self.weights = dict(spec.initial_weights)
        self.last_gross_return = 0.0
        self.last_net_return = 0.0
        self.last_tax_paid_usd = 0.0
        self.last_transaction_cost_usd = 0.0
        self.last_turnover = 0.0
        self.period_starting_capital_usd = self.capital_usd

    def _asset_returns(self) -> tuple[dict[str, float], dict[str, float]]:
        gross: dict[str, float] = {}
        net: dict[str, float] = {}
        for asset_id, asset in self.asset_map.items():
            gross_return = (
                asset.annual_gross_return
                + asset.fx_sensitivity * self.model.fx_shock_pct
                - asset.funding_sensitivity
                * (self.model.funding_rate - self.model.base_funding_rate)
            )
            tax_rate = (
                asset.capital_gain_share * self.model.capital_gains_tax_rate
                + asset.income_share * self.model.dividend_withholding_rate
            )
            gross[asset_id] = gross_return
            net[asset_id] = gross_return - max(0.0, gross_return) * tax_rate
        return gross, net

    def _target_weights(self, net_returns: Mapping[str, float]) -> dict[str, float]:
        scores = {
            asset_id: net_return
            - self.spec.risk_aversion * self.asset_map[asset_id].risk_score
            + self.spec.liquidity_preference
            * self.asset_map[asset_id].liquidity_score
            for asset_id, net_return in net_returns.items()
        }
        minimum_score = min(scores.values())
        positive_scores = {
            asset_id: max(score - minimum_score + 0.02, 0.02)
            for asset_id, score in scores.items()
        }
        score_total = sum(positive_scores.values())
        target = {
            asset_id: score / score_total
            for asset_id, score in positive_scores.items()
        }

        non_cash_ids = [asset_id for asset_id in target if asset_id != "cash"]
        if "cash" in target and non_cash_ids:
            target["cash"] = max(target["cash"], self.spec.cash_minimum_weight)
            non_cash_total = sum(target[asset_id] for asset_id in non_cash_ids)
            remaining = 1.0 - target["cash"]
            for asset_id in non_cash_ids:
                target[asset_id] = remaining * target[asset_id] / non_cash_total
        return target

    def step(self) -> None:
        gross_returns, net_asset_returns = self._asset_returns()
        target = self._target_weights(net_asset_returns)
        next_weights = {
            asset_id: self.weights[asset_id]
            + self.spec.adjustment_speed
            * (target[asset_id] - self.weights[asset_id])
            for asset_id in self.weights
        }
        next_weights = _enforce_cash_floor(
            next_weights, self.spec.cash_minimum_weight
        )

        self.period_starting_capital_usd = self.capital_usd
        gross_pnl = 0.0
        tax_paid = 0.0
        for asset_id, weight in self.weights.items():
            asset = self.asset_map[asset_id]
            exposure = self.capital_usd * weight
            gross_return = gross_returns[asset_id]
            gross_pnl += exposure * gross_return
            positive_gain = exposure * max(0.0, gross_return)
            tax_rate = (
                asset.capital_gain_share * self.model.capital_gains_tax_rate
                + asset.income_share * self.model.dividend_withholding_rate
            )
            tax_paid += positive_gain * tax_rate

        turnover = 0.5 * sum(
            abs(next_weights[asset_id] - self.weights[asset_id])
            for asset_id in self.weights
        )
        transaction_cost = (
            self.capital_usd * turnover * self.model.transaction_tax_rate
        )
        net_pnl = gross_pnl - tax_paid - transaction_cost
        self.last_gross_return = gross_pnl / self.capital_usd
        self.last_net_return = net_pnl / self.capital_usd
        self.last_tax_paid_usd = tax_paid
        self.last_transaction_cost_usd = transaction_cost
        self.last_turnover = turnover
        self.capital_usd = max(0.0, self.capital_usd + net_pnl)
        self.weights = next_weights


def _enforce_cash_floor(
    weights: Mapping[str, float], cash_minimum: float
) -> dict[str, float]:
    result = dict(weights)
    if "cash" not in result:
        return result
    non_cash = [asset_id for asset_id in result if asset_id != "cash"]
    if not non_cash:
        result["cash"] = 1.0
        return result
    result["cash"] = max(result["cash"], cash_minimum)
    total_non_cash = sum(result[asset_id] for asset_id in non_cash)
    remaining = 1.0 - result["cash"]
    if total_non_cash <= 0:
        for asset_id in non_cash:
            result[asset_id] = remaining / len(non_cash)
    else:
        for asset_id in non_cash:
            result[asset_id] = remaining * result[asset_id] / total_non_cash
    return result


class TaxInvestmentModel(Model):
    """Stylised multi-investor tax and asset-allocation model.

    One model step represents one synthetic year. Tax components are applied
    to positive gross returns using explicit scenario weights; this is not a
    jurisdiction-specific tax computation.
    """

    INTERVENTION_BOUNDS: Final[dict[str, tuple[float, float]]] = {
        "capital_gains_tax_rate": (0.0, 1.0),
        "dividend_withholding_rate": (0.0, 1.0),
        "transaction_tax_rate": (0.0, 0.25),
        "fx_shock_pct": (-0.5, 0.5),
        "funding_rate": (0.0, 1.0),
    }

    def __init__(
        self,
        investor_specs: tuple[InvestorSpec, ...] = DEFAULT_INVESTORS,
        asset_assumptions: tuple[AssetAssumption, ...] = DEFAULT_ASSETS,
        *,
        capital_gains_tax_rate: float = 0.15,
        dividend_withholding_rate: float = 0.10,
        transaction_tax_rate: float = 0.002,
        fx_shock_pct: float = 0.0,
        funding_rate: float = 0.10,
        base_funding_rate: float = 0.10,
        seed: int = 42,
    ) -> None:
        if not investor_specs:
            raise ValueError("at least one investor archetype is required")
        if not asset_assumptions:
            raise ValueError("at least one asset assumption is required")
        asset_map = {asset.asset_id: asset for asset in asset_assumptions}
        if len(asset_map) != len(asset_assumptions):
            raise ValueError("asset_id values must be unique")
        if "cash" not in asset_map:
            raise ValueError("a cash asset is required for liquidity constraints")

        investor_ids = [investor.investor_id for investor in investor_specs]
        if len(investor_ids) != len(set(investor_ids)):
            raise ValueError("investor_id values must be unique")
        for investor in investor_specs:
            if set(investor.initial_weights) != set(asset_map):
                raise ValueError(
                    f"weights for {investor.investor_id} must cover every asset exactly"
                )

        super().__init__(rng=seed)
        self.capital_gains_tax_rate = _range(
            "capital_gains_tax_rate", capital_gains_tax_rate, 0.0, 1.0
        )
        self.dividend_withholding_rate = _range(
            "dividend_withholding_rate", dividend_withholding_rate, 0.0, 1.0
        )
        self.transaction_tax_rate = _range(
            "transaction_tax_rate", transaction_tax_rate, 0.0, 0.25
        )
        self.fx_shock_pct = _range("fx_shock_pct", fx_shock_pct, -0.5, 0.5)
        self.funding_rate = _range("funding_rate", funding_rate, 0.0, 1.0)
        self.base_funding_rate = _range(
            "base_funding_rate", base_funding_rate, 0.0, 1.0
        )

        self.world_version = 1
        self.interventions: list[dict[str, float | int | str]] = []
        self.total_capital_usd = sum(
            investor.opening_capital_usd for investor in investor_specs
        )
        self.total_gross_pnl_usd = 0.0
        self.total_tax_paid_usd = 0.0
        self.total_transaction_cost_usd = 0.0
        self.capital_weighted_net_return = 0.0
        self.asset_allocations: dict[str, float] = {
            asset_id: 0.0 for asset_id in asset_map
        }
        self.asset_map = asset_map

        for spec in investor_specs:
            InvestorAgent(self, spec, asset_map)

        self.datacollector = DataCollector(
            model_reporters={
                "step": "steps",
                "world_version": "world_version",
                "total_capital_usd": "total_capital_usd",
                "total_gross_pnl_usd": "total_gross_pnl_usd",
                "total_tax_paid_usd": "total_tax_paid_usd",
                "total_transaction_cost_usd": "total_transaction_cost_usd",
                "capital_weighted_net_return": "capital_weighted_net_return",
            }
        )
        self.datacollector.collect(self)

    def apply_intervention(self, intervention_type: str, value: float) -> int:
        """Apply a versioned policy or macro shock to this simulation only."""
        if intervention_type not in self.INTERVENTION_BOUNDS:
            raise ValueError(f"unsupported intervention: {intervention_type}")
        lower, upper = self.INTERVENTION_BOUNDS[intervention_type]
        validated = _range(intervention_type, value, lower, upper)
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
        """Advance one synthetic financial year."""
        self.agents.do("step")
        agents = tuple(self.agents)
        starting_capital = sum(
            agent.period_starting_capital_usd for agent in agents
        )
        self.total_capital_usd = sum(agent.capital_usd for agent in agents)
        self.total_gross_pnl_usd = sum(
            agent.period_starting_capital_usd * agent.last_gross_return
            for agent in agents
        )
        self.total_tax_paid_usd = sum(
            agent.last_tax_paid_usd for agent in agents
        )
        self.total_transaction_cost_usd = sum(
            agent.last_transaction_cost_usd for agent in agents
        )
        self.capital_weighted_net_return = (
            (self.total_capital_usd - starting_capital) / starting_capital
            if starting_capital > 0
            else 0.0
        )
        if self.total_capital_usd > 0:
            self.asset_allocations = {
                asset_id: sum(
                    agent.capital_usd * agent.weights[asset_id]
                    for agent in agents
                ) / self.total_capital_usd
                for asset_id in self.asset_map
            }
        self.datacollector.collect(self)

    def final_metrics(self) -> dict[str, float | int | dict[str, float]]:
        """Return the last observed aggregate metrics."""
        return {
            "step": int(self.steps),
            "world_version": int(self.world_version),
            "total_capital_usd": self.total_capital_usd,
            "total_gross_pnl_usd": self.total_gross_pnl_usd,
            "total_tax_paid_usd": self.total_tax_paid_usd,
            "total_transaction_cost_usd": self.total_transaction_cost_usd,
            "capital_weighted_net_return": self.capital_weighted_net_return,
            "asset_allocations": dict(self.asset_allocations),
        }


def default_investment_model(seed: int = 42) -> TaxInvestmentModel:
    """Create the fully synthetic default tax/investment benchmark."""
    return TaxInvestmentModel(seed=seed)
