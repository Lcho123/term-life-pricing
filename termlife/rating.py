"""Weight (build) rating: turns height and weight into a mortality multiplier.

Insurers rate build with height/weight charts. Applicants outside the standard range
get a "table rating", where each table adds about 25% to standard mortality
(Table 2 = 150%, Table 4 = 200%). This module uses BMI bands as a simple stand-in.

ASSUMPTION: the bands and multipliers below are illustrative. Real build charts vary by
company, age and sex, and very high BMIs are often declined rather than rated.
"""

# (weight status, lowest BMI in the band, mortality multiplier, underwriting label)
WEIGHT_CLASSES = [
    ("underweight",   0.0, 1.25, "Table 1"),
    ("normal",       18.5, 1.00, "Standard"),
    ("overweight",   25.0, 1.00, "Standard"),
    ("obese_1",      30.0, 1.25, "Table 1"),
    ("obese_2",      35.0, 1.50, "Table 2"),
    ("obese_3",      40.0, 2.00, "Table 4"),
]
_MULTIPLIER = {name: mult for name, _, mult, _ in WEIGHT_CLASSES}


def bmi(height_in, weight_lb):
    """Body mass index from height in inches and weight in pounds."""
    return 703.0 * weight_lb / height_in ** 2


def weight_status(bmi_value):
    """Weight status band for a BMI (the last band whose lower bound it reaches)."""
    status = WEIGHT_CLASSES[0][0]
    for name, lower, _, _ in WEIGHT_CLASSES:
        if bmi_value >= lower:
            status = name
    return status


def weight_multiplier(status):
    if status not in _MULTIPLIER:
        raise ValueError(f"weight_status must be one of {list(_MULTIPLIER)}, got {status!r}")
    return _MULTIPLIER[status]
