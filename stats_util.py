"""Small statistics helpers for the Phase 8 reports."""
from math import ceil, comb, sqrt


def wilson(passed, total, z=1.96):
    """95% Wilson score interval for a proportion, as (low, high) fractions."""
    if total == 0:
        return 0.0, 0.0
    p = passed / total
    d = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / d
    half = z * sqrt(p * (1 - p) / total + z * z / (4 * total * total)) / d
    return max(0.0, centre - half), min(1.0, centre + half)


def sign_test_p(broke, fixed):
    """Two-sided exact sign test on the questions whose result changed (McNemar)."""
    n = broke + fixed
    if n == 0:
        return 1.0
    low = min(broke, fixed)
    return min(1.0, 2 * sum(comb(n, k) for k in range(low + 1)) / 2 ** n)


def time_stats(seconds):
    xs = sorted(seconds)
    n = len(xs)
    median = xs[n // 2] if n % 2 else (xs[n // 2 - 1] + xs[n // 2]) / 2
    return {"mean": sum(xs) / n, "median": median, "p95": xs[min(n - 1, ceil(0.95 * n) - 1)], "max": xs[-1]}