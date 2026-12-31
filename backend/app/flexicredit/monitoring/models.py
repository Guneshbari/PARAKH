"""Domain models and enums for FlexiCredit Early-Warning & Stress Monitoring (Priority 7)."""
from __future__ import annotations

import enum
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional


class SignalCode(str, enum.Enum):
    """Seven canonical early-warning signal families."""

    PAYOUT_DECLINE = "PAYOUT_DECLINE"
    INCOME_GAP = "INCOME_GAP"
    REDUCED_WORK_ACTIVITY = "REDUCED_WORK_ACTIVITY"
    ESSENTIAL_EXPENSE_INCREASE = "ESSENTIAL_EXPENSE_INCREASE"
    OBLIGATION_INCREASE = "OBLIGATION_INCREASE"
    LIQUIDITY_BUFFER_DECLINE = "LIQUIDITY_BUFFER_DECLINE"
    REPEATED_SCENARIO_SHORTFALL = "REPEATED_SCENARIO_SHORTFALL"


class WarningSeverity(str, enum.Enum):
    """Configurable warning severity levels."""

    INFO = "INFO"
    LOW = "LOW"
    MODERATE = "MODERATE"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


SEVERITY_ORDER: Dict[WarningSeverity, int] = {
    WarningSeverity.INFO: 0,
    WarningSeverity.LOW: 1,
    WarningSeverity.MODERATE: 2,
    WarningSeverity.HIGH: 3,
    WarningSeverity.CRITICAL: 4,
}


class WarningStatus(str, enum.Enum):
    """Lifecycle states of a persisted financial warning."""

    ACTIVE = "ACTIVE"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"
    SUPERSEDED = "SUPERSEDED"
    EXPIRED = "EXPIRED"


class WarningEventType(str, enum.Enum):
    """Immutable lifecycle history event types."""

    CREATED = "CREATED"
    SEVERITY_CHANGED = "SEVERITY_CHANGED"
    EVIDENCE_UPDATED = "EVIDENCE_UPDATED"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"
    SUPERSEDED = "SUPERSEDED"
    EXPIRED = "EXPIRED"


class SignalEvaluationStatus(str, enum.Enum):
    """Outcome of evaluating one signal family."""

    TRIGGERED = "TRIGGERED"
    NORMAL = "NORMAL"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class NotificationChannel(str, enum.Enum):
    """Supported notification delivery channels (in-app only in Priority 7)."""

    IN_APP_ONLY = "IN_APP_ONLY"


@dataclass(frozen=True)
class NormalizedIncomeObservation:
    """Read-only projection of a Priority 2 IncomeEvent for monitoring."""

    event_id: str
    source_id: str
    source_name: str
    net_amount: Decimal
    currency: str
    event_date: date
    status: str  # SETTLED, DELAYED, PENDING, REVERSED, REFUNDED, FAILED
    recurrence_classification: str  # REGULAR, IRREGULAR, SEASONAL_PATTERN, INSUFFICIENT_HISTORY, UNCLASSIFIED


@dataclass(frozen=True)
class AffordabilitySnapshotPoint:
    """Read-only projection of a persisted Priority 4 AffordabilityAssessment."""

    assessment_id: str
    created_at: datetime
    currency: str
    classification: str
    evidence_sufficient: bool
    essential_monthly_expenses: Optional[Decimal]
    existing_monthly_obligations: Optional[Decimal]
    eligible_liquid_reserves: Optional[Decimal]
    required_minimum_liquidity_reserve: Optional[Decimal]
    liquidity_fresh: bool


@dataclass(frozen=True)
class RepaymentShortfallPoint:
    """Read-only projection of a distinct persisted P3/P4/P6 run outcome."""

    source_type: str  # P4_AFFORDABILITY | P6_REPAYMENT
    source_id: str
    created_at: datetime
    is_expected_shortfall: bool
    is_stress_only_shortfall: bool


@dataclass(frozen=True)
class MonitoringInputSnapshot:
    """Authoritative, read-only upstream evidence snapshot for one applicant."""

    applicant_profile_id: str
    applicant_segment: str
    currency: str
    as_of_date: date
    income_observations: List[NormalizedIncomeObservation] = field(default_factory=list)
    affordability_history: List[AffordabilitySnapshotPoint] = field(default_factory=list)
    shortfall_points: List[RepaymentShortfallPoint] = field(default_factory=list)
    recent_activity_days: Optional[int] = None
    baseline_activity_days: Optional[int] = None
    activity_evidence_source: Optional[str] = None
    expense_provenance: str = "DECLARED"
    evidence_fresh: bool = True


@dataclass(frozen=True)
class SignalEvaluationResult:
    """Deterministic evaluation output for a single signal family."""

    signal_code: SignalCode
    status: SignalEvaluationStatus
    severity: WarningSeverity
    observed_value: Optional[str]
    baseline_value: Optional[str]
    threshold_value: Optional[str]
    percentage_change: Optional[str]
    unit: str
    window_start: date
    window_end: date
    source_context: str
    source_identifiers: List[str]
    evidence_fresh: bool
    explanation: str
    deduplication_key: str
    evidence_fingerprint: str
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class MonitoringEvaluationOutput:
    """Complete deterministic output of Priority 7 monitoring evaluation."""

    monitoring_policy_version: str
    severity_policy_version: str
    deduplication_policy_version: str
    currency: str
    as_of_date: date
    triggered_count: int
    normal_count: int
    insufficient_evidence_count: int
    signals: List[SignalEvaluationResult]
    summary: str
    policy_snapshot: Dict[str, Any]
