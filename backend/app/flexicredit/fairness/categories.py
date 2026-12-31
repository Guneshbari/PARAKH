"""Worker category definitions and provenance-preserving cohort assignment (Priority 8)."""
from __future__ import annotations

import enum
from typing import Optional, Tuple

FAIRNESS_EVALUATION_VERSION = "credora-worker-fairness-v1.0.0"
COHORT_DEFINITION_VERSION = "credora-worker-cohorts-v1.0.0"
METRIC_CONTRACT_VERSION = "credora-fairness-metrics-v1.0.0"


class WorkerCategory(str, enum.Enum):
    """Canonical worker-type reporting cohorts."""

    DELIVERY_PARTNER = "DELIVERY_PARTNER"
    RIDE_HAILING_DRIVER = "RIDE_HAILING_DRIVER"
    FREELANCER = "FREELANCER"
    DAILY_WAGE_WORKER = "DAILY_WAGE_WORKER"
    MULTI_SOURCE_WORKER = "MULTI_SOURCE_WORKER"
    UNKNOWN_OR_UNCLASSIFIED = "UNKNOWN_OR_UNCLASSIFIED"


class DatasetOrigin(str, enum.Enum):
    """Strict separation between real applicant records and synthetic benchmarks."""

    REAL_PRODUCTION = "REAL_PRODUCTION"
    SYNTHETIC_BENCHMARK = "SYNTHETIC_BENCHMARK"


_GIG_WORK_TYPE_MAP = {
    "DELIVERY": WorkerCategory.DELIVERY_PARTNER,
    "DELIVERY_PARTNER": WorkerCategory.DELIVERY_PARTNER,
    "DELIVERY_PLATFORM": WorkerCategory.DELIVERY_PARTNER,
    "RIDE_HAILING": WorkerCategory.RIDE_HAILING_DRIVER,
    "RIDE_HAILING_DRIVER": WorkerCategory.RIDE_HAILING_DRIVER,
    "DRIVER": WorkerCategory.RIDE_HAILING_DRIVER,
    "FREELANCE": WorkerCategory.FREELANCER,
    "FREELANCER": WorkerCategory.FREELANCER,
    "DAILY_WAGE": WorkerCategory.DAILY_WAGE_WORKER,
    "DAILY_WAGE_WORKER": WorkerCategory.DAILY_WAGE_WORKER,
    "MULTI_SOURCE": WorkerCategory.MULTI_SOURCE_WORKER,
    "MULTI_SOURCE_WORKER": WorkerCategory.MULTI_SOURCE_WORKER,
}


def assign_worker_category(
    *,
    gig_work_type: Optional[str],
    active_income_source_count: int = 0,
    explicit_benchmark_category: Optional[WorkerCategory] = None,
) -> Tuple[WorkerCategory, str]:
    """Assign worker category strictly from explicit schema fields or benchmark metadata.

    Never infers category from platform names, applicant names, or locations.
    """
    if explicit_benchmark_category is not None:
        return explicit_benchmark_category, "EXPLICIT_BENCHMARK_LABEL"

    if active_income_source_count >= 2:
        return WorkerCategory.MULTI_SOURCE_WORKER, "MULTI_SOURCE_ACTIVE_LEDGER"

    if gig_work_type:
        norm = gig_work_type.strip().upper()
        if norm in _GIG_WORK_TYPE_MAP:
            return _GIG_WORK_TYPE_MAP[norm], "EXPLICIT_GIG_WORK_TYPE"

    return WorkerCategory.UNKNOWN_OR_UNCLASSIFIED, "UNCLASSIFIED_OR_MISSING"
