# Term Life Pricing and Reserve Model (Python)

A small, transparent model that prices level term life insurance with a profit test and
calculates statutory-style reserves, using published SOA/AAA mortality tables.
It prices any combination of issue age, term, face amount, **gender**, **smoker status** and **weight status**.

**Base case:** 20-year level term, male nonsmoker, normal weight, issue age 35, $500,000 face, annual premiums.

## What it does
1. **Mortality by risk class**: loads select-and-ultimate tables from SOA XTbML files (mort.soa.org) into CSV.
   - Pricing: *2015 VBT Smoker Distinct* tables (male/female, smoker/nonsmoker, ANB; SOA tables 3265 to 3268), the best-estimate experience tables.
   - Valuation: *2017 Loaded CSO Smoker Distinct* tables (SOA tables 3291 to 3294), the statutory valuation tables.
2. **Weight rating**: height and weight give a BMI, the BMI gives a weight status, and the weight status gives a table rating that multiplies mortality (see `termlife/rating.py`).
3. **Reserves**: net level premium (NLP) and 1-year full preliminary term (FPT, a simplified stand-in for CRVM) reserves, plus a **deficiency reserve** when the gross premium is below the valuation net premium (common for rated smokers).
4. **Profit test**: annual projection of premiums, commissions, expenses, deaths, lapses, investment income and reserve changes, which gives a profit signature, IRR, NPV, profit margin and breakeven year.
5. **Premium solve**: finds the gross premium that earns a 10% target IRR, then builds rate grids by gender, smoker status, issue age (25 to 55) and term (10, 20, 30), plus a weight-rating table.
6. **Sensitivities**: mortality ±10%, lapses ±25%, earned rate −100bp, expenses +20%, and the choice of reserve method.

## Results (base assumptions)
| Item | Value |
|---|---|
| Annual gross premium | **$548.48** ($1.097 per $1,000) |
| Valuation net premium (FPT renewal) | $477.26, below gross, so no deficiency reserve |
| IRR / breakeven | 10.0% / year 10 |
| Peak NLP reserve | about $2,815 per policy, in year 12 |

20-year term, annual premium per $1,000 (standard weight):

| Issue age | Female NS | Female SM | Male NS | Male SM |
|---|---|---|---|---|
| 25 | 0.688 | 1.012 | 0.834 | 1.344 |
| 35 | 0.964 | 1.912 | 1.097 | 2.335 |
| 45 | 1.764 | 4.637 | 2.252 | 5.596 |
| 55 | 4.102 | 11.619 | 5.544 | 15.406 |

Weight rating, base case (male nonsmoker 35, 20-year, $500k):

| Weight status | BMI | Rating | Mortality | Annual premium |
|---|---|---|---|---|
| Underweight | under 18.5 | Table 1 | 125% | $641.92 |
| Normal / overweight | 18.5 to 30 | Standard | 100% | $548.48 |
| Obese class 1 | 30 to 35 | Table 1 | 125% | $641.92 |
| Obese class 2 | 35 to 40 | Table 2 | 150% | $735.24 |
| Obese class 3 | 40+ | Table 4 | 200% | $932.52 |

| Sensitivity at base premium | IRR | Profit margin |
|---|---|---|
| Mortality +10% | 5.8% | −4.3% |
| Mortality −10% | 13.4% | +4.3% |
| Lapses +25% | 10.3% | +0.3% |
| Lapses −25% | 9.5% | −0.5% |
| Earned rate −100bp | 7.9% | −2.4% |
| Maintenance expense +20% | 8.0% | −2.3% |
| NLP instead of FPT reserves | 8.6% | −2.2% |

Takeaway: mortality is the dominant risk. Lapses move IRR only a little. Higher lapses slightly *raise* IRR,
so the product is mildly lapse-supported: a lapsing policy gets no cash value, so its reserve is released as
profit, and money tied up in reserves earns only 4.5% against a 10% hurdle.
Reserve method matters because higher early reserves lock up capital that only earns 4.5% against a 10% hurdle.

Full output: `output/premium_grid.csv`, `output/cashflows_age35_20yr.csv`, `output/reserves.csv`, `output/sensitivities.csv`.

## Assumptions (all illustrative, not company data)
| Assumption | Value | Note |
|---|---|---|
| Pricing mortality | 100% of 2015 VBT smoker-distinct select & ultimate | No preferred/standard split within a smoker class |
| Weight rating | BMI bands: under 18.5 and 30 to 35 = 125%, 35 to 40 = 150%, 40+ = 200% | Real build charts use height/weight by age and sex; very high BMIs are often declined |
| Rated reserves | Weight rating also applied to CSO | Set `rate_reserves_for_weight=False` to turn off |
| Lapses | 10%, 7%, 6%, 5%, then 4% per year | No shock lapse modeled since coverage ends at year 20 |
| Earned rate | 4.5% | On reserves and cash flows held during the year |
| Target IRR | 10% | Also the discount rate for NPV |
| Commission | 90% first year, 3% renewal | |
| Premium tax | 2% | |
| Issue expense | $250 + $0.50 per $1,000 | |
| Maintenance | $60 per policy, inflating 2% | |
| Valuation rate | 3.5% | Confirm the NAIC prescribed rate for the issue year |
| Timing | Premium and expenses at start of year, decrements at end | Lapses get no cash value |

## Simplifications (and what a real company would do)
- Reserves are **not** full VM-20 (NPR with select factors, plus deterministic and stochastic reserves). The NLP/FPT reserves here show the mechanics.
- Weight is the only medical rating; blood pressure, cholesterol, family history and other preferred criteria are not modeled.
- No mortality improvement, reinsurance, taxes, required capital or policy fees.
- Annual (not monthly) time steps and a single risk class.

## Run it
```bash
pip install -r requirements.txt
python run_model.py          # full report: base case, rate grids, weight table, sensitivities, charts
python -m pytest -q          # 13 sanity checks

# Price one applicant (BMI is worked out from height in inches and weight in pounds)
python run_model.py --quote --age 42 --term 20 --gender female --smoker --height 65 --weight 190
```
To change assumptions, edit `termlife/assumptions.py` or pass overrides in Python:
`Assumptions().with_(issue_age=45, term=10, gender="female", smoker=True, weight_status="obese_1")`.
To use another table, download its XML from mort.soa.org and run
`python tools/extract_soa_table.py t3266.xml data/vbt15_female_ns_anb`.

## Project layout
```
data/                  SOA tables converted to CSV
termlife/mortality.py  select & ultimate table lookup by gender and smoker class
termlife/rating.py     BMI to weight status to mortality multiplier
termlife/reserves.py   NLP, FPT and deficiency reserves
termlife/profit_test.py cash flow projection, IRR, premium solver
termlife/assumptions.py all assumptions in one place
run_model.py           base case, rate grid, sensitivities, charts
tests/test_model.py    recursion and closed-form checks
```

## Roadmap (next steps that make good interview stories)
1. Replace BMI bands with preferred/super-preferred classes using the 2015 VBT relative risk tables.
2. Add mortality improvement (e.g., MIM-2021) and a YRT reinsurance treaty.
3. Monthly projection and a modal premium factor.
4. VM-20 NPR with the prescribed select mortality factors.
5. A one-page Excel version that ties to the Python output (many teams still price in Excel/VBA).

Mortality data: Society of Actuaries / American Academy of Actuaries, mort.soa.org.
