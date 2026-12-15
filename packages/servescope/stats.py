"""Shared interpolated benchmark statistics without application imports."""

from __future__ import annotations


def percentile(data: list[float], p: float) -> float:
    """Return the existing linearly interpolated percentile, rounded to 0.01.

    Parameters
    ----------
    data : list[float]
        Numeric observations; an empty list returns zero for legacy callers.
    p : float
        Percentile from 0 to 100.

    Returns
    -------
    float
        Interpolated value rounded to two decimal places.
    """
    if not data:
        return 0.0
    sorted_data = sorted(data)
    idx = (p / 100) * (len(sorted_data) - 1)
    lo, hi = int(idx), min(int(idx) + 1, len(sorted_data) - 1)
    frac = idx - lo
    return round(sorted_data[lo] + frac * (sorted_data[hi] - sorted_data[lo]), 2)
