"""Pricing and valuation assumptions. Every value marked ASSUMPTION is illustrative, not company data."""
from dataclasses import dataclass, field, replace

import numpy as np

from .rating import weight_multiplier


@dataclass(frozen=True)
class Assumptions:
    # Policy
    issue_age: int = 35
    term: int = 20                       # level premium period = coverage period
    face: float = 500_000.0

    # Risk class (rating inputs)
    gender: str = "male"                 # "male" or "female": picks the mortality table
    smoker: bool = False                 # picks the smoker or nonsmoker table
    weight_status: str = "normal"        # see termlife/rating.py; use rating.weight_status(bmi) to derive
    rate_reserves_for_weight: bool = True  # ASSUMPTION: rated policies also hold reserves on rated CSO

    # Pricing basis
    mortality_multiplier: float = 1.00   # ASSUMPTION: 100% of 2015 VBT (no company experience)
    earned_rate: float = 0.045           # ASSUMPTION: net investment earned rate on reserves
    hurdle_rate: float = 0.10            # ASSUMPTION: target IRR / discount rate for profits
    lapse_rates: tuple = (0.10, 0.07, 0.06, 0.05, 0.04)  # ASSUMPTION: by policy year, last value repeats
    lapse_multiplier: float = 1.00

    # Expenses (ASSUMPTION: rough industry-style magnitudes)
    first_year_commission: float = 0.90  # % of first-year premium
    renewal_commission: float = 0.03     # % of renewal premium
    premium_tax: float = 0.02            # % of every premium
    issue_expense: float = 250.0         # per policy, year 1
    issue_expense_per_1000: float = 0.50 # per $1,000 face, year 1
    maintenance_expense: float = 60.0    # per policy per year
    expense_inflation: float = 0.02

    # Valuation (statutory-style) basis
    valuation_rate: float = 0.035        # ASSUMPTION: check the NAIC rate for the issue year
    reserve_method: str = "fpt"          # "nlp" (net level) or "fpt" (1-year full preliminary term)

    def pricing_multiplier(self):
        """Total multiple of the pricing table: weight rating x sensitivity multiplier."""
        return weight_multiplier(self.weight_status) * self.mortality_multiplier

    def valuation_multiplier(self):
        return weight_multiplier(self.weight_status) if self.rate_reserves_for_weight else 1.0

    def describe(self):
        return (f"{self.term}-year term, {self.gender} {'smoker' if self.smoker else 'nonsmoker'}, "
                f"age {self.issue_age}, weight {self.weight_status}, ${self.face:,.0f} face")

    def lapses(self):
        rates = list(self.lapse_rates)
        rates += [rates[-1]] * max(0, self.term - len(rates))
        return np.minimum(np.array(rates[: self.term]) * self.lapse_multiplier, 1.0)

    def with_(self, **kw):
        return replace(self, **kw)
