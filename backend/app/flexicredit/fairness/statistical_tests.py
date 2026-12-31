"""Statistical confidence intervals (Wilson & deterministic bootstrap) for Priority 8."""
from __future__ import annotations

import math
import random
from dataclasses import dataclass
from typing import Any, Dict, List, Optional


@dataclass(frozen=True)
class MetricRate:
    """Proportion metric with exact numerator, denominator, and 95% Wilson CI."""

    numerator: int
    denominator: int
    rate: Optional[float]
    ci_lower: Optional[float]
    ci_upper: Optional[float]
    is_small_sample: bool
    unit: str = "proportion"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "numerator": self.numerator,
            "denominator": self.denominator,
            "rate": self.rate,
            "ci_lower": self.ci_lower,
            "ci_upper": self.ci_upper,
            "is_small_sample": self.is_small_sample,
            "unit": self.unit,
        }


def wilson_confidence_interval(k: int, n: int, z: float = 1.96) -> tuple[Optional[float], Optional[float]]:
    """Compute 95% Wilson score confidence interval for binary proportion k/n."""
    if n <= 0:
        return None, None
    p = k / n
    z2 = z * z
    denom = 1.0 + (z2 / n)
    center = (p + (z2 / (2.0 * n))) / denom
    half = (z * math.sqrt((p * (1.0 - p) / n) + (z2 / (4.0 * n * n)))) / denom
    return round(max(0.0, center - half), 4), round(min(1.0, center + half), 4)


def compute_rate_metric(
    numerator: int,
    denominator: int,
    *,
    min_sample_size: int = 5,
    unit: str = "proportion",
) -> MetricRate:
    """Compute rate with small-sample suppression when denominator < min_sample_size."""
    if denominator <= 0 or denominator < min_sample_size:
        return MetricRate(
            numerator=numerator,
            denominator=denominator,
            rate=None,
            ci_lower=None,
            ci_upper=None,
            is_small_sample=True,
            unit=unit,
        )
    rate = round(numerator / denominator, 4)
    lo, hi = wilson_confidence_interval(numerator, denominator)
    return MetricRate(
        numerator=numerator,
        denominator=denominator,
        rate=rate,
        ci_lower=lo,
        ci_upper=hi,
        is_small_sample=False,
        unit=unit,
    )


def bootstrap_mean_ci(
    values: List[float],
    *,
    min_sample_size: int = 5,
    seed: int = 42,
    n_boot: int = 200,
) -> Dict[str, Any]:
    """Deterministic bootstrap 95% CI for continuous metrics."""
    n = len(values)
    if n == 0 or n < min_sample_size:
        return {
            "sample_count": n,
            "mean": None,
            "ci_lower": None,
            "ci_upper": None,
            "is_small_sample": True,
        }
    mean_val = round(sum(values) / n, 2)
    rng = random.Random(seed)
    means: List[float] = []
    for _ in range(n_boot):
        sample = [values[rng.randrange(n)] for _ in range(n)]
        means.append(sum(sample) / n)
    means.sort()
    lo_idx = max(0, int(0.025 * n_boot))
    hi_idx = min(n_boot - 1, int(0.975 * n_boot))
    return {
        "sample_count": n,
        "mean": mean_val,
        "ci_lower": round(means[lo_idx], 2),
        "ci_upper": round(means[hi_idx], 2),
        "is_small_sample": False,
    }
