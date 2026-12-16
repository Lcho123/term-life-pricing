"""Annual profit test for a level term policy and premium solve for a target IRR.

Timing (per policy year): premiums, commissions and expenses at the start of the year;
deaths and lapses at the end of the year; lapses get no cash value. Reserves are
held per policy in force and earn the earned rate.
"""
import numpy as np
import pandas as pd

from .mortality import pricing_table, valuation_table
from .reserves import deficiency_reserve, reserves


def cash_flows(gross_premium, a):
    """Project per-policy-issued cash flows. `gross_premium` is the annual premium per policy.
    The mortality tables follow the policy's gender and smoker class; weight rating is a multiplier."""
    price_tbl = pricing_table(a.gender, a.smoker)
    val_tbl = valuation_table(a.gender, a.smoker)
    n = a.term
    years = np.arange(1, n + 1)

    # --- Decrements (pricing basis) ---
    qd = price_tbl.q(a.issue_age, n, a.pricing_multiplier())   # probability of death in year t
    w = a.lapses()
    w[-1] = 0.0                  # coverage ends at n; no separate lapse in the final year
    qw = (1 - qd) * w            # lapses happen at year end, only among those who survived
    p_tau = 1 - qd - qw          # probability of staying in force through the year
    inforce_boy = np.concatenate([[1.0], np.cumprod(p_tau)[:-1]])  # policies in force at start of year t

    # --- Reserves (valuation basis), per policy, index t = 0..n ---
    q_val = val_tbl.q(a.issue_age, n, a.valuation_multiplier())
    V_unit, net_prem = reserves(q_val, a.valuation_rate, a.reserve_method)
    # Basic reserve plus a deficiency reserve when the gross premium is below the net premium
    deficiency = deficiency_reserve(q_val, a.valuation_rate, net_prem * a.face, gross_premium, a.reserve_method)
    V = V_unit * a.face + deficiency

    comm_rate = np.where(years == 1, a.first_year_commission, a.renewal_commission)
    expenses = (
        gross_premium * (comm_rate + a.premium_tax)
        + a.maintenance_expense * (1 + a.expense_inflation) ** (years - 1)
        + np.where(years == 1, a.issue_expense + a.issue_expense_per_1000 * a.face / 1000, 0.0)
    )

    # --- Profit per policy in force at the start of each year ---
    # Start with last year's reserve plus premium less expenses, earn interest for the year,
    # then pay death claims and set up the reserve for policies still in force.
    investment_income = (V[:-1] + gross_premium - expenses) * a.earned_rate
    death_claims = qd * a.face
    reserve_eoy = p_tau * V[1:]
    profit_per_inforce = V[:-1] + gross_premium - expenses + investment_income - death_claims - reserve_eoy

    df = pd.DataFrame({
        "year": years,
        "attained_age": a.issue_age + years - 1,
        "q_death": qd,
        "q_lapse": qw,
        "inforce_boy": inforce_boy,
        "premium": gross_premium * inforce_boy,
        "expenses": expenses * inforce_boy,
        "death_claims": death_claims * inforce_boy,
        "investment_income": investment_income * inforce_boy,
        "reserve_boy": V[:-1] * inforce_boy,
        "reserve_eoy": reserve_eoy * inforce_boy,
        "profit": profit_per_inforce * inforce_boy,  # profit signature
    })
    df.attrs["valuation_net_premium"] = net_prem * a.face
    df.attrs["deficiency_reserve_held"] = bool(deficiency.any())
    return df


def npv(values, rate):
    t = np.arange(1, len(values) + 1)
    return float(np.sum(values / (1 + rate) ** t))


def irr(values, lo=-0.99, hi=10.0, tol=1e-10):
    """IRR by bisection (profits treated as end-of-year). None if no sign change."""
    f = lambda r: npv(values, r)
    if f(lo) * f(hi) > 0:
        return None
    for _ in range(200):
        mid = (lo + hi) / 2
        if f(lo) * f(mid) <= 0:
            hi = mid
        else:
            lo = mid
        if hi - lo < tol:
            break
    return (lo + hi) / 2


def metrics(df, a):
    profits = df["profit"].to_numpy()
    pv_prem = npv(df["premium"].to_numpy(), a.hurdle_rate) * (1 + a.hurdle_rate)  # premiums at BOY
    pv_profit = npv(profits, a.hurdle_rate)
    breakeven = next((int(y) for y, c in zip(df["year"], np.cumsum(profits)) if c >= 0), None)
    return {
        "irr": irr(profits),
        "npv_at_hurdle": pv_profit,
        "profit_margin": pv_profit / pv_prem,
        "breakeven_year": breakeven,
    }


def solve_premium(a, lo=1.0, hi=None):
    """Annual gross premium per policy so that NPV of profits at the hurdle rate is zero
    (i.e. the policy just earns the target IRR)."""
    hi = hi or a.face * 0.20   # wide enough for old, rated smokers
    f = lambda g: npv(cash_flows(g, a)["profit"].to_numpy(), a.hurdle_rate)
    if f(lo) > 0 or f(hi) < 0:
        raise ValueError("premium not bracketed; widen lo/hi")
    for _ in range(100):
        mid = (lo + hi) / 2
        if f(mid) < 0:
            lo = mid
        else:
            hi = mid
        if hi - lo < 0.005:
            break
    return round(hi, 2)
