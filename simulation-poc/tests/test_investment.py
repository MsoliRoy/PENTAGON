from __future__ import annotations

import pytest

from pentagon_simulation_poc.investment import (
    DEFAULT_INVESTORS,
    InvestorSpec,
    TaxInvestmentModel,
)


def run_investment(seed: int = 29, steps: int = 8):
    model = TaxInvestmentModel(seed=seed)
    for _ in range(steps):
        model.step()
    return model.datacollector.get_model_vars_dataframe().to_dict(orient="records")


def test_portfolio_weights_remain_normalised() -> None:
    model = TaxInvestmentModel()
    for _ in range(12):
        model.step()

    for agent in model.agents:
        assert sum(agent.weights.values()) == pytest.approx(1.0)
        assert all(weight >= 0 for weight in agent.weights.values())
        assert agent.weights["cash"] >= agent.spec.cash_minimum_weight - 1e-9


def test_capital_and_tax_values_remain_non_negative() -> None:
    model = TaxInvestmentModel()
    for _ in range(12):
        model.step()

    assert model.total_capital_usd >= 0
    assert model.total_tax_paid_usd >= 0
    assert model.total_transaction_cost_usd >= 0


def test_fixed_seed_run_is_repeatable() -> None:
    assert run_investment(seed=29) == run_investment(seed=29)


def test_higher_tax_rate_reduces_net_pnl_when_all_else_is_equal() -> None:
    fixed_specs = tuple(
        InvestorSpec(
            investor.investor_id,
            investor.investor_type,
            investor.opening_capital_usd,
            investor.initial_weights,
            investor.risk_aversion,
            investor.liquidity_preference,
            investor.cash_minimum_weight,
            adjustment_speed=0.0,
        )
        for investor in DEFAULT_INVESTORS
    )
    low_tax = TaxInvestmentModel(
        investor_specs=fixed_specs,
        capital_gains_tax_rate=0.10,
        dividend_withholding_rate=0.05,
    )
    high_tax = TaxInvestmentModel(
        investor_specs=fixed_specs,
        capital_gains_tax_rate=0.30,
        dividend_withholding_rate=0.20,
    )
    low_tax.step()
    high_tax.step()

    assert high_tax.total_tax_paid_usd > low_tax.total_tax_paid_usd
    assert high_tax.total_capital_usd < low_tax.total_capital_usd


def test_policy_intervention_is_versioned_and_bounded() -> None:
    model = TaxInvestmentModel()
    version = model.apply_intervention("capital_gains_tax_rate", 0.25)

    assert version == 2
    assert model.interventions[-1]["value"] == pytest.approx(0.25)

    with pytest.raises(ValueError):
        model.apply_intervention("fx_shock_pct", 0.75)


def test_invalid_weights_are_rejected() -> None:
    with pytest.raises(ValueError):
        InvestorSpec(
            "invalid",
            "institutional",
            10_000,
            {"listed_equity": 0.5, "cash": 0.4},
            0.2,
            0.1,
        )
