"""Statutory-style net premium reserves for level term (mortality + interest only)."""
import numpy as np


def _term_values(q, i):
    """A^1 and annuity-due for each duration t=0..n (values at t=n are 0)."""
    n = len(q)
    v = 1.0 / (1.0 + i)
    A = np.zeros(n + 1)
    a = np.zeros(n + 1)
    for t in range(n - 1, -1, -1):
        A[t] = v * q[t] + v * (1 - q[t]) * A[t + 1]
        a[t] = 1.0 + v * (1 - q[t]) * a[t + 1]
    return A, a


def net_level_reserve(q, i):
    """Terminal reserves per $1 face, t=0..n, net level premium method."""
    A, a = _term_values(q, i)
    P = A[0] / a[0]
    return A - P * a, P


def fpt_reserve(q, i):
    """1-year full preliminary term: year 1 net premium = cost of insurance, reserve at t=1 is 0,
    then net level reserve on the remaining n-1 years."""
    V = np.zeros(len(q) + 1)
    V_rest, P_renewal = net_level_reserve(q[1:], i)
    V[1:] = V_rest
    return V, P_renewal


def renewal_annuity(q, i, method="fpt"):
    """Annuity-due for the remaining net premiums at each duration t=0..n.
    Used for the deficiency reserve. Under FPT the level net premium starts in year 2."""
    if method == "nlp":
        return _term_values(q, i)[1]
    a = np.zeros(len(q) + 1)
    a[1:] = _term_values(q[1:], i)[1]
    return a


def deficiency_reserve(q, i, net_premium, gross_premium, method="fpt"):
    """If the gross premium is below the valuation net premium, statutory rules require
    an extra reserve: the present value of the shortfall over the remaining premium years.
    Both premiums must be in the same units (per $1 face or per policy)."""
    shortfall = max(0.0, net_premium - gross_premium)
    return shortfall * renewal_annuity(q, i, method)


def reserves(q, i, method="fpt"):
    if method == "nlp":
        return net_level_reserve(q, i)
    if method == "fpt":
        return fpt_reserve(q, i)
    raise ValueError(f"unknown reserve method {method!r}")
