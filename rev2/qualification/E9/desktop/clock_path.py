"""Exact feasibility of ordered UTC observations, in microseconds."""
from fractions import Fraction


def advance(window, point, elapsed, *, cross_boot=False):
    """Return the reachable interval, or None if no assignment is possible.

    Each constraint links neighbors only. The image of an interval plus
    the allowed elapsed interval is again an interval. Intersecting with
    this point therefore keeps every reachable time, with no local reset.
    """
    utc, error = point['utc_us'], point['uncertainty_us']
    if (not all(type(x) is int for x in (utc, error, elapsed))
            or error <= 0 or elapsed < 0):
        raise ValueError('invalid clock observation')
    low, high = utc-error, utc+error
    if window is not None:
        if cross_boot:
            # Only a minimum across a reset. Power-off time is unknown.
            low = max(low, window[0]+Fraction(4000*elapsed, 4001))
        else:
            # The in-boot acceptance contract uses elapsed/4000, and
            # includes equality at both limits. No binary float rounding.
            low = max(low, window[0]+Fraction(3999*elapsed, 4000))
            high = min(high, window[1]+Fraction(4001*elapsed, 4000))
    return (low, high) if low <= high else None
