"""Versioned monitoring, severity, and deduplication policy configuration (Priority 7)."""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP
from typing import Any, Dict, Optional

MONITORING_POLICY_VERSION = "credora-early-warning-v1.0.0"
SEVERITY_POLICY_VERSION = "credora-warning-severity-v1.0.0"
DEDUPLICATION_POLICY_VERSION = "credora-warning-deduplication-v1.0.0"

_Q4 = Decimal("0.0001")


def dec4(val: Any) -> Decimal:
    if isinstance(val, float):
        raise ValueError("Binary float is not permitted in monitoring thresholds; use Decimal or str.")
    return Decimal(str(val)).quantize(_Q4, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class MonitoringPolicy:
    """Versioned, configurable thresholds for deterministic early-warning monitoring.

    All thresholds are provisional configurable policy defaults, NOT empirically
    validated regulatory standards or predictive default probabilities.
    """

    monitoring_policy_version: str = MONITORING_POLICY_VERSION
    severity_policy_version: str = SEVERITY_POLICY_VERSION
    deduplication_policy_version: str = DEDUPLICATION_POLICY_VERSION

    recent_window_days: int = 30
    baseline_window_days: int = 60
    max_evidence_age_days: int = 90
    min_baseline_income_events: int = 2
    min_recent_income_events: int = 1
    min_gap_cadence_events: int = 3

    # PAYOUT_DECLINE thresholds (fraction drop, e.g. 0.2000 = 20% decline)
    payout_decline_low_pct: Decimal = Decimal("0.2000")
    payout_decline_moderate_pct: Decimal = Decimal("0.3000")
    payout_decline_high_pct: Decimal = Decimal("0.4500")
    payout_decline_critical_pct: Decimal = Decimal("0.6000")

    # INCOME_GAP thresholds (multiplier of median payout interval + min days)
    income_gap_min_days: int = 14
    income_gap_moderate_mult: Decimal = Decimal("1.7500")
    income_gap_high_mult: Decimal = Decimal("2.5000")
    income_gap_critical_mult: Decimal = Decimal("3.5000")

    # REDUCED_WORK_ACTIVITY thresholds (fraction drop in active events/days)
    activity_decline_low_pct: Decimal = Decimal("0.2500")
    activity_decline_moderate_pct: Decimal = Decimal("0.4000")
    activity_decline_high_pct: Decimal = Decimal("0.6000")

    # ESSENTIAL_EXPENSE_INCREASE & OBLIGATION_INCREASE thresholds (fraction increase)
    expense_increase_low_pct: Decimal = Decimal("0.1500")
    expense_increase_moderate_pct: Decimal = Decimal("0.2500")
    expense_increase_high_pct: Decimal = Decimal("0.4000")
    expense_increase_critical_pct: Decimal = Decimal("0.6000")

    obligation_increase_low_pct: Decimal = Decimal("0.1500")
    obligation_increase_moderate_pct: Decimal = Decimal("0.2500")
    obligation_increase_high_pct: Decimal = Decimal("0.4000")
    obligation_increase_critical_pct: Decimal = Decimal("0.6000")

    # LIQUIDITY_BUFFER_DECLINE thresholds
    liquidity_decline_low_pct: Decimal = Decimal("0.2000")
    liquidity_decline_moderate_pct: Decimal = Decimal("0.3500")
    liquidity_decline_high_pct: Decimal = Decimal("0.5000")

    # REPEATED_SCENARIO_SHORTFALL counts (distinct persisted runs)
    repeated_shortfall_min_runs: int = 2
    repeated_shortfall_high_runs: int = 3

    def validate(self) -> "MonitoringPolicy":
        if not (7 <= self.recent_window_days <= 90):
            raise ValueError("recent_window_days must be in [7, 90].")
        if not (14 <= self.baseline_window_days <= 180):
            raise ValueError("baseline_window_days must be in [14, 180].")
        if not (1 <= self.max_evidence_age_days <= 365):
            raise ValueError("max_evidence_age_days must be in [1, 365].")
        if not (
            Decimal("0.0500")
            <= self.payout_decline_low_pct
            < self.payout_decline_moderate_pct
            < self.payout_decline_high_pct
            < self.payout_decline_critical_pct
            <= Decimal("0.9500")
        ):
            raise ValueError("Invalid payout_decline threshold ordering.")
        if not (
            Decimal("1.1000")
            <= self.income_gap_moderate_mult
            < self.income_gap_high_mult
            < self.income_gap_critical_mult
            <= Decimal("10.0000")
        ):
            raise ValueError("Invalid income_gap multiplier ordering.")
        if not (
            Decimal("0.0500")
            <= self.expense_increase_low_pct
            < self.expense_increase_moderate_pct
            < self.expense_increase_high_pct
            < self.expense_increase_critical_pct
            <= Decimal("5.0000")
        ):
            raise ValueError("Invalid expense_increase threshold ordering.")
        if not (
            Decimal("0.0500")
            <= self.obligation_increase_low_pct
            < self.obligation_increase_moderate_pct
            < self.obligation_increase_high_pct
            < self.obligation_increase_critical_pct
            <= Decimal("5.0000")
        ):
            raise ValueError("Invalid obligation_increase threshold ordering.")
        if self.repeated_shortfall_min_runs < 2 or self.repeated_shortfall_high_runs < self.repeated_shortfall_min_runs:
            raise ValueError("Invalid repeated_shortfall run count thresholds.")
        return self

    def to_dict(self) -> Dict[str, Any]:
        return {
            "monitoring_policy_version": self.monitoring_policy_version,
            "severity_policy_version": self.severity_policy_version,
            "deduplication_policy_version": self.deduplication_policy_version,
            "recent_window_days": self.recent_window_days,
            "baseline_window_days": self.baseline_window_days,
            "max_evidence_age_days": self.max_evidence_age_days,
            "min_baseline_income_events": self.min_baseline_income_events,
            "min_recent_income_events": self.min_recent_income_events,
            "min_gap_cadence_events": self.min_gap_cadence_events,
            "thresholds": {
                "payout_decline": {
                    "low": str(self.payout_decline_low_pct),
                    "moderate": str(self.payout_decline_moderate_pct),
                    "high": str(self.payout_decline_high_pct),
                    "critical": str(self.payout_decline_critical_pct),
                },
                "income_gap": {
                    "min_days": self.income_gap_min_days,
                    "moderate_mult": str(self.income_gap_moderate_mult),
                    "high_mult": str(self.income_gap_high_mult),
                    "critical_mult": str(self.income_gap_critical_mult),
                },
                "activity_decline": {
                    "low": str(self.activity_decline_low_pct),
                    "moderate": str(self.activity_decline_moderate_pct),
                    "high": str(self.activity_decline_high_pct),
                },
                "expense_increase": {
                    "low": str(self.expense_increase_low_pct),
                    "moderate": str(self.expense_increase_moderate_pct),
                    "high": str(self.expense_increase_high_pct),
                    "critical": str(self.expense_increase_critical_pct),
                },
                "obligation_increase": {
                    "low": str(self.obligation_increase_low_pct),
                    "moderate": str(self.obligation_increase_moderate_pct),
                    "high": str(self.obligation_increase_high_pct),
                    "critical": str(self.obligation_increase_critical_pct),
                },
                "liquidity_decline": {
                    "low": str(self.liquidity_decline_low_pct),
                    "moderate": str(self.liquidity_decline_moderate_pct),
                    "high": str(self.liquidity_decline_high_pct),
                },
                "repeated_shortfall": {
                    "min_runs": self.repeated_shortfall_min_runs,
                    "high_runs": self.repeated_shortfall_high_runs,
                },
            },
            "governance_note": (
                "Provisional configurable early-warning policy defaults; NOT empirically validated "
                "lending standards, NOT credit predictions, and NOT loan rejections."
            ),
        }


def get_default_monitoring_policy(
    overrides: Optional[Dict[str, Any]] = None,
) -> MonitoringPolicy:
    if not overrides:
        return MonitoringPolicy().validate()
    return MonitoringPolicy(
        recent_window_days=int(overrides.get("recent_window_days", 30)),
        baseline_window_days=int(overrides.get("baseline_window_days", 60)),
        max_evidence_age_days=int(overrides.get("max_evidence_age_days", 90)),
        payout_decline_low_pct=dec4(overrides.get("payout_decline_low_pct", "0.2000")),
        payout_decline_moderate_pct=dec4(overrides.get("payout_decline_moderate_pct", "0.3000")),
        payout_decline_high_pct=dec4(overrides.get("payout_decline_high_pct", "0.4500")),
        payout_decline_critical_pct=dec4(overrides.get("payout_decline_critical_pct", "0.6000")),
        income_gap_min_days=int(overrides.get("income_gap_min_days", 14)),
        expense_increase_low_pct=dec4(overrides.get("expense_increase_low_pct", "0.1500")),
        obligation_increase_low_pct=dec4(overrides.get("obligation_increase_low_pct", "0.1500")),
        liquidity_decline_low_pct=dec4(overrides.get("liquidity_decline_low_pct", "0.2000")),
    ).validate()
