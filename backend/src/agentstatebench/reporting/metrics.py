"""Shared calculations for benchmark metrics."""

from __future__ import annotations

from collections.abc import Iterable


def percentile(values: Iterable[float], percentage: float) -> float:
    """Return an interpolated percentile, or zero when no values are present."""

    ordered = sorted(float(value) for value in values)
    if not ordered:
        return 0.0
    if not 0 <= percentage <= 100:
        raise ValueError("percentage must be between 0 and 100")
    position = (len(ordered) - 1) * percentage / 100
    lower = int(position)
    upper = min(lower + 1, len(ordered) - 1)
    fraction = position - lower
    value = ordered[lower] + (ordered[upper] - ordered[lower]) * fraction
    return round(value, 3)


def latency_percentiles(values: Iterable[float]) -> dict[str, float]:
    """Return p50, p95, and p99 latency values in milliseconds."""

    values = tuple(values)
    return {
        "p50_latency_ms": percentile(values, 50),
        "p95_latency_ms": percentile(values, 95),
        "p99_latency_ms": percentile(values, 99),
    }
