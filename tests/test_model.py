"""Sanity checks. Run with:  python -m pytest -q   (or  python tests/test_model.py)"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from termlife.assumptions import Assumptions
from termlife.mortality import pricing_table, valuation_table
from termlife.profit_test import cash_flows, metrics, npv, solve_premium
from termlife.rating import bmi, weight_status
from termlife.reserves import fpt_reserve, net_level_reserve


def test_table_lookup_select_then_ultimate():
    t = pricing_table()
    q = t.q(35, 30)
    assert q[0] == t.select[(35, 1)]
    assert q[25] == t.ultimate[35 + 25]  # duration 26 is past the 25-year select period


def test_nlp_reserve_starts_and_ends_at_zero():
    V, _ = net_level_reserve(valuation_table().q(35, 20), 0.035)
    assert abs(V[0]) < 1e-12 and abs(V[-1]) < 1e-12


def test_reserve_recursion():
    q = valuation_table().q(35, 20)
    i = 0.035
    V, P = net_level_reserve(q, i)
    for t in range(20):
        assert np.isclose((V[t] + P) * (1 + i), q[t] + (1 - q[t]) * V[t + 1])


def test_constant_q_closed_form():
    q, i, n = 0.01, 0.05, 10
    _, P = net_level_reserve(np.full(n, q), i)
    v = 1 / (1 + i)
    A = sum(v ** (k + 1) * (1 - q) ** k * q for k in range(n))
    a = sum(v ** k * (1 - q) ** k for k in range(n))
    assert np.isclose(P, A / a)


def test_fpt_first_year_reserve_zero():
    V, _ = fpt_reserve(valuation_table().q(35, 20), 0.035)
    assert V[0] == 0 and V[1] == 0 and abs(V[-1]) < 1e-12


def test_solved_premium_hits_hurdle():
    a = Assumptions()
    G = solve_premium(a)
    m = metrics(cash_flows(G, a), a)
    assert abs(m["irr"] - a.hurdle_rate) < 1e-3


def test_higher_mortality_needs_higher_premium():
    a = Assumptions()
    assert solve_premium(a.with_(mortality_multiplier=1.2)) > solve_premium(a)


def test_profit_equals_income_statement():
    """Profit = premium - expenses - claims + investment income - increase in reserve."""
    a = Assumptions()
    df = cash_flows(550.0, a)
    income = (df.premium - df.expenses - df.death_claims + df.investment_income
              - (df.reserve_eoy - df.reserve_boy))
    assert np.allclose(df.profit, income)


def test_reserve_method_does_not_change_npv_at_earned_rate():
    """Reserves only move profit between years. Discounted at the rate they earn,
    total value is the same whatever the reserve method (a classic profit-test identity)."""
    a = Assumptions()
    vals = [npv(cash_flows(550.0, a.with_(reserve_method=m))["profit"].to_numpy(), a.earned_rate)
            for m in ("nlp", "fpt")]
    assert np.isclose(vals[0], vals[1])


def test_risk_class_ordering():
    """Smokers pay more than nonsmokers; women pay less than men at the same age."""
    a = Assumptions()
    assert solve_premium(a.with_(smoker=True)) > solve_premium(a)
    assert solve_premium(a.with_(gender="female")) < solve_premium(a)


def test_bmi_and_weight_status():
    assert round(bmi(70, 160), 1) == 23.0
    assert weight_status(23.0) == "normal"
    assert weight_status(30.0) == "obese_1"   # band boundaries belong to the higher band
    assert weight_status(17.0) == "underweight"


def test_weight_rating_scales_mortality():
    a = Assumptions()
    q_std = cash_flows(550.0, a)["q_death"].to_numpy()
    q_rated = cash_flows(550.0, a.with_(weight_status="obese_2"))["q_death"].to_numpy()
    assert np.allclose(q_rated, q_std * 1.5)


def test_deficiency_reserve_only_when_gross_below_net():
    a = Assumptions()
    net = cash_flows(550.0, a).attrs["valuation_net_premium"]
    assert not cash_flows(net + 1, a).attrs["deficiency_reserve_held"]
    low = cash_flows(net - 50, a)
    assert low.attrs["deficiency_reserve_held"]
    assert low.reserve_boy.iloc[1] > cash_flows(net + 1, a).reserve_boy.iloc[1]


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
