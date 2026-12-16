"""Run the term life pricing model and write results to output/.

    python run_model.py                      # full report for the base case + rate grids
    python run_model.py --quote --age 42 --term 20 --gender female --smoker --height 65 --weight 190
                                             # price one applicant
"""
import argparse
from pathlib import Path

import pandas as pd

from termlife.assumptions import Assumptions
from termlife.mortality import pricing_table, valuation_table
from termlife.profit_test import cash_flows, metrics, solve_premium
from termlife.rating import WEIGHT_CLASSES, bmi, weight_status
from termlife.reserves import fpt_reserve, net_level_reserve

OUT = Path(__file__).resolve().parent / "output"
OUT.mkdir(exist_ok=True)


def quote(a):
    """Price one policy and print the key results."""
    G = solve_premium(a)
    df = cash_flows(G, a)
    m = metrics(df, a)
    net = df.attrs["valuation_net_premium"]
    print(f"\n{a.describe()}")
    print(f"  Pricing mortality : {pricing_table(a.gender, a.smoker).name} x {a.pricing_multiplier():.0%}")
    print(f"  Reserve basis     : {valuation_table(a.gender, a.smoker).name} x {a.valuation_multiplier():.0%}, "
          f"{a.valuation_rate:.2%}, method={a.reserve_method}")
    print(f"  Annual premium    : ${G:,.2f}  (${G / a.face * 1000:.3f} per $1,000)")
    print(f"  Valuation net prem: ${net:,.2f}" + ("  (gross below net: deficiency reserve held)" if df.attrs["deficiency_reserve_held"] else ""))
    print(f"  IRR {m['irr']:.2%} | profit margin {m['profit_margin']:.2%} | breakeven year {m['breakeven_year']}")
    return G, df


def reserve_table(a):
    q = valuation_table(a.gender, a.smoker).q(a.issue_age, a.term, a.valuation_multiplier())
    nlp, _ = net_level_reserve(q, a.valuation_rate)
    fpt, _ = fpt_reserve(q, a.valuation_rate)
    df = pd.DataFrame({"duration": range(a.term + 1), "nlp_reserve": nlp * a.face, "fpt_reserve": fpt * a.face})
    df.to_csv(OUT / "reserves.csv", index=False, float_format="%.2f")
    peak = df.loc[df.nlp_reserve.idxmax()]
    print(f"\nNLP reserve peaks at ${peak.nlp_reserve:,.0f} in year {int(peak.duration)}; FPT reserve at t=1 is $0")
    return df


def premium_grid(base):
    """Rate per $1,000 for every gender x smoker x term x issue age (standard weight)."""
    rows = []
    for gender in ("male", "female"):
        for smoker in (False, True):
            for term in (10, 20, 30):
                for age in (25, 30, 35, 40, 45, 50, 55):
                    a = base.with_(gender=gender, smoker=smoker, term=term, issue_age=age)
                    G = solve_premium(a)
                    rows.append({"gender": gender, "smoker": smoker, "term": term, "issue_age": age,
                                 "annual_premium": G, "rate_per_1000": round(G / a.face * 1000, 3)})
    grid = pd.DataFrame(rows)
    grid.to_csv(OUT / "premium_grid.csv", index=False)
    print(f"\n20-year term, annual premium per $1,000 (standard weight, target IRR {base.hurdle_rate:.0%}):")
    t20 = grid[grid.term == 20].assign(cls=lambda d: d.gender.str[0].str.upper() + d.smoker.map({False: " NS", True: " SM"}))
    print(t20.pivot(index="issue_age", columns="cls", values="rate_per_1000").to_string())
    return grid


def weight_grid(base):
    """Effect of weight status on the base policy's premium."""
    rows = []
    for name, lower, mult, label in WEIGHT_CLASSES:
        G = solve_premium(base.with_(weight_status=name))
        rows.append({"weight_status": name, "bmi_from": lower, "underwriting": label,
                     "mortality_multiplier": mult, "annual_premium": G})
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "weight_rating.csv", index=False)
    print(f"\nWeight status, {base.describe()}:")
    print(df.to_string(index=False))
    return df


def sensitivities(a, G):
    cases = {
        "Base": a,
        "Mortality +10%": a.with_(mortality_multiplier=1.10),
        "Mortality -10%": a.with_(mortality_multiplier=0.90),
        "Lapses +25%": a.with_(lapse_multiplier=1.25),
        "Lapses -25%": a.with_(lapse_multiplier=0.75),
        "Earned rate -100bp": a.with_(earned_rate=a.earned_rate - 0.01),
        "Maintenance exp +20%": a.with_(maintenance_expense=a.maintenance_expense * 1.2),
        "Net level reserves": a.with_(reserve_method="nlp"),
    }
    rows = []
    for name, s in cases.items():
        m = metrics(cash_flows(G, s), s)
        rows.append({"scenario": name, **m})
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "sensitivities.csv", index=False, float_format="%.4f")
    print(f"\nSensitivities at the base premium ${G:,.2f}:")
    print(df.to_string(index=False, formatters={"irr": "{:.2%}".format, "profit_margin": "{:.2%}".format,
                                                "npv_at_hurdle": "{:,.0f}".format}))
    return df


def charts(df, res):
    try:
        import matplotlib.pyplot as plt
    except ImportError:
        print("\n(matplotlib not installed: skipping charts)")
        return
    fig, ax = plt.subplots(1, 2, figsize=(11, 4))
    ax[0].bar(df.year, df.profit, color="#3a6ea5")
    ax[0].axhline(0, color="black", lw=0.8)
    ax[0].set(title="Profit signature per policy issued", xlabel="Policy year", ylabel="$")
    ax[1].plot(res.duration, res.nlp_reserve, label="Net level premium")
    ax[1].plot(res.duration, res.fpt_reserve, label="1-yr full prelim. term")
    ax[1].set(title="Statutory-style reserve per policy", xlabel="Duration", ylabel="$")
    ax[1].legend()
    fig.tight_layout()
    fig.savefig(OUT / "charts.png", dpi=150)
    print(f"\nCharts saved to {OUT / 'charts.png'}")


def parse_args():
    p = argparse.ArgumentParser(description="Price a level term life policy.")
    p.add_argument("--quote", action="store_true", help="price one policy only (skip the full report)")
    p.add_argument("--age", type=int, default=35)
    p.add_argument("--term", type=int, default=20)
    p.add_argument("--face", type=float, default=500_000)
    p.add_argument("--gender", choices=["male", "female"], default="male")
    p.add_argument("--smoker", action="store_true")
    p.add_argument("--weight-status", choices=[c[0] for c in WEIGHT_CLASSES], default="normal")
    p.add_argument("--height", type=float, help="inches; with --weight, sets weight status from BMI")
    p.add_argument("--weight", type=float, help="pounds")
    return p.parse_args()


if __name__ == "__main__":
    args = parse_args()
    status = args.weight_status
    if args.height and args.weight:
        b = bmi(args.height, args.weight)
        status = weight_status(b)
        print(f"BMI {b:.1f} -> weight status {status}")
    a = Assumptions(issue_age=args.age, term=args.term, face=args.face, gender=args.gender,
                    smoker=args.smoker, weight_status=status)
    G, df = quote(a)
    df.to_csv(OUT / f"cashflows_{args.gender}_{'sm' if args.smoker else 'ns'}_age{a.issue_age}_{a.term}yr.csv",
              index=False, float_format="%.2f")
    if not args.quote:
        res = reserve_table(a)
        premium_grid(a)
        weight_grid(a)
        sensitivities(a, G)
        charts(df, res)
