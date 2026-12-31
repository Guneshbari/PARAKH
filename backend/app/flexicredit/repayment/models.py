"""Immutable internal domain models for FlexiCredit Adaptive Repayment Optimization (Priority 6)."""
from __future__ import annotations

import enum
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any, Dict, List, Optional


class RepaymentFrequency(str, enum.Enum):
    """Supported periodic repayment frequencies."""

    MONTHLY = "MONTHLY"
    BIWEEKLY = "BIWEEKLY"
    WEEKLY = "WEEKLY"


class FeeTreatment(str, enum.Enum):
    """How configured simulation fees are applied to the schedule."""

    UPFRONT = "UPFRONT"
    FINANCED = "FINANCED"


class FeasibilityStatus(str, enum.Enum):
    """Hard-constraint feasibility classification for a candidate repayment plan."""

    FEASIBLE = "FEASIBLE"
    INFEASIBLE = "INFEASIBLE"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class OptimizationOutcomeStatus(str, enum.Enum):
    """Overall optimization run outcome."""

    FEASIBLE_PLANS_FOUND = "FEASIBLE_PLANS_FOUND"
    NO_FEASIBLE_PLAN = "NO_FEASIBLE_PLAN"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


@dataclass(frozen=True)
class ScheduleEntry:
    """Single installment line item in a deterministic amortization schedule."""

    installment_number: int
    repayment_date: date
    opening_principal: Decimal
    accrued_interest: Decimal
    fees_due: Decimal
    installment_amount: Decimal
    principal_repaid: Decimal
    interest_paid: Decimal
    closing_principal: Decimal

    def to_dict(self) -> Dict[str, Any]:
        return {
            "installment_number": self.installment_number,
            "repayment_date": self.repayment_date.isoformat(),
            "opening_principal": str(self.opening_principal),
            "accrued_interest": str(self.accrued_interest),
            "fees_due": str(self.fees_due),
            "installment_amount": str(self.installment_amount),
            "principal_repaid": str(self.principal_repaid),
            "interest_paid": str(self.interest_paid),
            "closing_principal": str(self.closing_principal),
        }


@dataclass(frozen=True)
class CandidateSpec:
    """Canonical specification of a single candidate repayment configuration."""

    candidate_id: str
    principal: Decimal
    annual_interest_rate_pct: Decimal
    flat_fee: Decimal
    percentage_fee_pct: Decimal
    fee_treatment: FeeTreatment
    tenure_months: int
    repayment_frequency: RepaymentFrequency
    start_date: date
    is_user_preferred: bool = False


@dataclass(frozen=True)
class AmortizationResult:
    """Complete reconciled amortization schedule and summary metrics."""

    periods_per_year: int
    tenure_periods: int
    periodic_rate: Decimal
    effective_annual_rate_pct: Decimal
    financed_principal: Decimal
    upfront_fee: Decimal
    financed_fee: Decimal
    total_fees: Decimal
    periodic_installment: Decimal
    monthly_equivalent_installment: Decimal
    total_interest: Decimal
    total_repayment: Decimal
    reconciled: bool
    schedule: List[ScheduleEntry]


@dataclass(frozen=True)
class ConstraintCheckResult:
    """Explicit result of evaluating one hard constraint."""

    code: str
    name: str
    passed: bool
    is_missing_evidence: bool
    actual_value: Optional[str]
    threshold_value: Optional[str]
    unit: str
    message: str

    def to_dict(self) -> Dict[str, Any]:
        return {
            "code": self.code,
            "name": self.name,
            "passed": self.passed,
            "is_missing_evidence": self.is_missing_evidence,
            "actual_value": self.actual_value,
            "threshold_value": self.threshold_value,
            "unit": self.unit,
            "message": self.message,
        }


@dataclass(frozen=True)
class EvaluatedPlan:
    """Candidate plan with schedule, feasibility checks, ranking, and explanation."""

    spec: CandidateSpec
    amortization: AmortizationResult
    feasibility_status: FeasibilityStatus
    constraints: List[ConstraintCheckResult]
    expected_installment_to_income: Optional[Decimal]
    stress_installment_to_income: Optional[Decimal]
    expected_total_dti: Optional[Decimal]
    stress_total_dti: Optional[Decimal]
    expected_headroom: Optional[Decimal]
    stress_headroom: Optional[Decimal]
    liquidity_reserve_headroom: Optional[Decimal]
    rank_position: Optional[int]
    ranking_score: Optional[Decimal]
    ranking_breakdown: Optional[Dict[str, str]]
    explanation: str
