"""Pydantic v2 request and response schemas for FlexiCredit Adaptive Repayment Optimization (Priority 6)."""
from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.flexicredit.repayment.models import (
    FeasibilityStatus,
    FeeTreatment,
    OptimizationOutcomeStatus,
    RepaymentFrequency,
)


class RepaymentOptimizationRequest(BaseModel):
    """Validated input contract for running adaptive repayment optimization."""

    applicant_profile_id: Optional[UUID] = None
    affordability_assessment_id: Optional[UUID] = None
    simulation_run_id: Optional[UUID] = None
    currency: str = Field(default="INR", min_length=3, max_length=3)

    principals: List[Decimal] = Field(..., min_length=1, max_length=5)
    annual_interest_rates_pct: List[Decimal] = Field(..., min_length=1, max_length=5)
    flat_fee: Decimal = Field(default=Decimal("0.00"), ge=Decimal("0.00"))
    percentage_fee_pct: Decimal = Field(default=Decimal("0.0000"), ge=Decimal("0.0000"))
    fee_treatments: List[FeeTreatment] = Field(default=[FeeTreatment.UPFRONT], min_length=1, max_length=2)
    tenures_months: List[int] = Field(default=[6, 12, 18], min_length=1, max_length=8)
    frequencies: List[RepaymentFrequency] = Field(
        default=[RepaymentFrequency.MONTHLY, RepaymentFrequency.BIWEEKLY],
        min_length=1,
        max_length=3,
    )
    start_dates: List[date] = Field(..., min_length=1, max_length=3)

    preferred_tenure_months: Optional[int] = Field(default=None, ge=1, le=60)
    preferred_frequency: Optional[RepaymentFrequency] = None
    preferred_start_date: Optional[date] = None

    max_acceptable_total_repayment: Optional[Decimal] = Field(default=None, gt=Decimal("0.00"))
    max_acceptable_total_interest: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"))
    preferred_max_installment: Optional[Decimal] = Field(default=None, gt=Decimal("0.00"))

    policy_overrides: Optional[Dict[str, Any]] = None

    @field_validator("currency")
    @classmethod
    def normalize_currency(cls, v: str) -> str:
        return v.strip().upper()

    @field_validator("principals")
    @classmethod
    def validate_principals(cls, vals: List[Decimal]) -> List[Decimal]:
        for v in vals:
            if v < Decimal("0.00"):
                raise ValueError("Principal values cannot be negative.")
        return vals

    @field_validator("annual_interest_rates_pct")
    @classmethod
    def validate_rates(cls, vals: List[Decimal]) -> List[Decimal]:
        for v in vals:
            if v < Decimal("0.0000"):
                raise ValueError("Annual interest rates cannot be negative.")
        return vals

    @field_validator("tenures_months")
    @classmethod
    def validate_tenures(cls, vals: List[int]) -> List[int]:
        for v in vals:
            if v < 1 or v > 60:
                raise ValueError("Tenures must be between 1 and 60 months.")
        return vals


class RepaymentScheduleEntryResponse(BaseModel):
    installment_number: int
    repayment_date: str
    opening_principal: str
    accrued_interest: str
    fees_due: str
    installment_amount: str
    principal_repaid: str
    interest_paid: str
    closing_principal: str


class RepaymentConstraintCheckResponse(BaseModel):
    code: str
    name: str
    passed: bool
    is_missing_evidence: bool
    actual_value: Optional[str] = None
    threshold_value: Optional[str] = None
    unit: str
    message: str


class RepaymentPlanSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    optimization_run_id: UUID
    candidate_id: str
    feasibility_status: FeasibilityStatus
    rank_position: Optional[int] = None
    ranking_score: Optional[Decimal] = None
    is_user_preferred: bool

    principal: Decimal
    annual_interest_rate_pct: Decimal
    effective_annual_rate_pct: Decimal
    flat_fee: Decimal
    percentage_fee_pct: Decimal
    fee_treatment: FeeTreatment
    total_fees: Decimal

    tenure_months: int
    tenure_periods: int
    repayment_frequency: RepaymentFrequency
    start_date: date

    periodic_installment: Decimal
    monthly_equivalent_installment: Decimal
    total_interest: Decimal
    total_repayment: Decimal

    expected_installment_to_income: Optional[Decimal] = None
    stress_installment_to_income: Optional[Decimal] = None
    expected_total_dti: Optional[Decimal] = None
    stress_total_dti: Optional[Decimal] = None
    expected_headroom: Optional[Decimal] = None
    stress_headroom: Optional[Decimal] = None
    liquidity_reserve_headroom: Optional[Decimal] = None

    constraints_snapshot: List[Dict[str, Any]]
    ranking_breakdown: Optional[Dict[str, Any]] = None
    explanation: str


class RepaymentPlanDetailResponse(RepaymentPlanSummaryResponse):
    schedule_entries: List[Dict[str, Any]]


class RepaymentOptimizationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    applicant_profile_id: UUID
    application_id: Optional[UUID] = None
    affordability_assessment_id: UUID
    simulation_run_id: Optional[UUID] = None
    applicant_segment: str
    outcome_status: OptimizationOutcomeStatus
    policy_version: str
    ranking_policy_version: str
    currency: str
    total_candidates: int
    feasible_count: int
    infeasible_count: int
    insufficient_evidence_count: int
    search_space_snapshot: Dict[str, Any]
    policy_snapshot: Dict[str, Any]
    summary: str
    created_at: datetime
    plans: List[RepaymentPlanSummaryResponse] = []


class RepaymentExplanationResponse(BaseModel):
    optimization_id: UUID
    outcome_status: OptimizationOutcomeStatus
    policy_version: str
    ranking_policy_version: str
    summary: str
    feasible_plans_count: int
    infeasible_plans_count: int
    insufficient_evidence_count: int
    disclaimer: str
    plan_explanations: List[Dict[str, Any]]


class RepaymentPolicyMetaResponse(BaseModel):
    policy_version: str
    ranking_policy_version: str
    max_candidates: int
    max_installment_to_income_ratio: str
    max_total_debt_to_income_ratio: str
    max_installment_to_residual_ratio: str
    min_post_installment_stress_residual: str
    require_strict_reserve_coverage: bool
    require_verified_evidence: bool
    min_principal: str
    max_principal: str
    min_annual_interest_rate_pct: str
    max_annual_interest_rate_pct: str
    min_tenure_months: int
    max_tenure_months: int
    ranking_weights: Dict[str, str]
    governance_note: str
