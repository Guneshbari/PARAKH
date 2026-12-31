"""Pydantic v2 schemas for FlexiCredit Dedicated Affordability Engine (Priority 4)."""
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.flexicredit.affordability.engine import AffordabilityClassification
from app.flexicredit.normalization import quantize_money, validate_currency
from app.models.applicant import ApplicantSegment


class AffordabilityAssumptionsOverride(BaseModel):
    """Validated overrides for versioned affordability safeguards."""

    model_config = ConfigDict(extra="forbid")

    max_repayment_to_residual_ratio: Optional[Decimal] = Field(default=None, ge=Decimal("0.10"), le=Decimal("0.90"))
    max_total_debt_to_income_ratio: Optional[Decimal] = Field(default=None, ge=Decimal("0.10"), le=Decimal("0.80"))
    min_liquidity_reserve_months: Optional[Decimal] = Field(default=None, ge=Decimal("0.00"), le=Decimal("12.00"))
    reserve_replenishment_months: Optional[Decimal] = Field(default=None, ge=Decimal("1.00"), le=Decimal("24.00"))
    max_liquidity_age_days: Optional[int] = Field(default=None, ge=1, le=365)
    require_verified_evidence: Optional[bool] = None


class AffordabilityAssessmentRequest(BaseModel):
    """Request schema for creating a deterministic affordability assessment."""

    model_config = ConfigDict(extra="forbid")

    application_id: Optional[UUID] = None
    simulation_run_id: Optional[UUID] = None
    proposed_emi: Decimal = Field(..., gt=Decimal("0"), le=Decimal("100000000.00"))
    currency: str = Field(default="INR", min_length=3, max_length=3)

    # Gig Worker / explicit financial declarations (optional for Students where DB records are used)
    essential_monthly_expenses: Optional[Decimal] = Field(default=None, ge=Decimal("0"), le=Decimal("100000000.00"))
    discretionary_monthly_expenses: Optional[Decimal] = Field(default=None, ge=Decimal("0"), le=Decimal("100000000.00"))
    existing_monthly_obligations: Optional[Decimal] = Field(default=None, ge=Decimal("0"), le=Decimal("100000000.00"))
    liquid_reserves: Optional[Decimal] = Field(default=None, ge=Decimal("0"), le=Decimal("100000000.00"))
    liquidity_as_of_date: Optional[date] = None

    assumptions_overrides: Optional[AffordabilityAssumptionsOverride] = None

    @field_validator("currency")
    @classmethod
    def _check_currency(cls, v: str) -> str:
        return validate_currency(v)

    @field_validator("proposed_emi")
    @classmethod
    def _check_emi(cls, v: Decimal) -> Decimal:
        return quantize_money(v)


class AffordabilityAssessmentResponse(BaseModel):
    """Persisted affordability assessment response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    applicant_profile_id: UUID
    application_id: Optional[UUID]
    simulation_run_id: Optional[UUID]
    applicant_segment: ApplicantSegment
    classification: AffordabilityClassification
    evidence_sufficient: bool
    policy_version: str
    currency: str
    proposed_emi: Decimal
    max_sustainable_emi_expected: Optional[Decimal]
    max_sustainable_emi_stress: Optional[Decimal]
    required_minimum_liquidity_reserve: Optional[Decimal]
    eligible_liquid_reserves: Optional[Decimal]
    input_snapshot: Optional[Dict[str, Any]]
    assumptions_snapshot: Optional[Dict[str, Any]]
    scenario_breakdown: Optional[Dict[str, Any]]
    explanation: str
    limitations: Optional[List[str]]
    created_at: datetime


class AffordabilityExplanationResponse(BaseModel):
    """Focused explainability view for an affordability assessment."""

    assessment_id: UUID
    classification: AffordabilityClassification
    policy_version: str
    explanation: str
    scenario_breakdown: Dict[str, Any]
    assumptions_snapshot: Dict[str, Any]
    limitations: List[str]


class AffordabilityAssumptionsMetaResponse(BaseModel):
    """Default affordability policy metadata."""

    policy_version: str
    max_repayment_to_residual_ratio: str
    max_total_debt_to_income_ratio: str
    min_liquidity_reserve_months: str
    reserve_replenishment_months: str
    max_liquidity_age_days: int
    require_verified_evidence: bool
    governance_note: str
