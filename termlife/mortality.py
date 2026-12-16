"""Select-and-ultimate mortality tables loaded from tidy CSVs.

A select table gives lower death rates in the first years after underwriting
(the life was just medically screened). After the select period (25 years for
these SOA tables) rates depend only on attained age: the ultimate table.
"""
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


class SelectUltimateTable:
    """q for a life issued at `issue_age`: select rates for the select period, ultimate after.

    Ages are age-nearest-birthday (ANB), matching the SOA tables used.
    """

    def __init__(self, prefix, name=None):
        self.name = name or prefix
        sel = pd.read_csv(DATA_DIR / f"{prefix}_select.csv")
        ult = pd.read_csv(DATA_DIR / f"{prefix}_ultimate.csv")
        self.select = sel.set_index(["issue_age", "duration"])["qx"]
        self.ultimate = ult.set_index("attained_age")["qx"]
        self.select_period = int(sel["duration"].max())
        self.max_age = int(ult["attained_age"].max())

    def q(self, issue_age, years, multiplier=1.0):
        """Annual death probabilities for policy years 1..years."""
        out = np.empty(years)
        for d in range(1, years + 1):           # d = policy year (duration), 1-based
            attained = issue_age + d - 1
            if attained >= self.max_age:        # end of table: everyone dies
                out[d - 1] = 1.0
            elif (issue_age, d) in self.select.index:
                out[d - 1] = self.select[(issue_age, d)]
            else:                               # past the select period
                out[d - 1] = self.ultimate[attained]
        # The multiplier scales mortality for sensitivities; a probability can't exceed 1.
        return np.minimum(out * multiplier, 1.0)


def _key(gender, smoker):
    if gender not in ("male", "female"):
        raise ValueError(f"gender must be 'male' or 'female', got {gender!r}")
    return gender, ("sm" if smoker else "ns")


@lru_cache(maxsize=None)  # read each CSV once per run
def pricing_table(gender="male", smoker=False):
    """Best-estimate table used to price: 2015 VBT smoker-distinct, ANB."""
    g, s = _key(gender, smoker)
    label = f"2015 VBT {g.title()} {'Smoker' if smoker else 'Nonsmoker'} ANB"
    return SelectUltimateTable(f"vbt15_{g}_{s}_anb", label)


@lru_cache(maxsize=None)
def valuation_table(gender="male", smoker=False):
    """Conservative statutory table used for reserves: 2017 Loaded CSO smoker-distinct, ANB."""
    g, s = _key(gender, smoker)
    label = f"2017 Loaded CSO {g.title()} {'Smoker' if smoker else 'Nonsmoker'} ANB"
    return SelectUltimateTable(f"cso17_{g}_{s}_anb", label)
