"""Deterministic severity mapping for Priority 7 early-warning signals."""
from __future__ import annotations

from decimal import Decimal

from app.flexicredit.monitoring.models import WarningSeverity
from app.flexicredit.monitoring.policy import MonitoringPolicy


def map_decline_severity(
    decline_ratio: Decimal,
    low: Decimal,
    moderate: Decimal,
    high: Decimal,
    critical: Decimal | None = None,
) -> WarningSeverity | None:
    """Map a positive decline ratio (e.g. 0.35 = 35% drop) to WarningSeverity or None."""
    if critical is not None and decline_ratio >= critical:
        return WarningSeverity.CRITICAL
    if decline_ratio >= high:
        return WarningSeverity.HIGH
    if decline_ratio >= moderate:
        return WarningSeverity.MODERATE
    if decline_ratio >= low:
        return WarningSeverity.LOW
    return None


def map_income_gap_severity(
    gap_days: int,
    ratio_to_median: Decimal,
    policy: MonitoringPolicy,
) -> WarningSeverity | None:
    if gap_days < policy.income_gap_min_days:
        return None
    if ratio_to_median >= policy.income_gap_critical_mult:
        return WarningSeverity.CRITICAL
    if ratio_to_median >= policy.income_gap_high_mult:
        return WarningSeverity.HIGH
    if ratio_to_median >= policy.income_gap_moderate_mult:
        return WarningSeverity.MODERATE
    return None
