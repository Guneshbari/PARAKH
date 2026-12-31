"""Pydantic v2 schemas for FlexiCredit Comparison & Explainable Reports (Priority 5)."""
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class FlexiCreditComparisonResponse(BaseModel):
    """Canonical comparison & report payload."""

    report_contract_version: str
    title: str
    generated_at_utc: str
    business_timezone: str
    applicant_reference: str
    applicant_segment: str
    is_synthetic_demo: bool
    synthetic_label: str
    currency: str
    source_identifiers: Dict[str, Any]
    income_profile_summary: Dict[str, Any]
    fixed_vs_variable_comparison: Dict[str, Any]
    scenarios: Dict[str, Any]
    affordability: Optional[Dict[str, Any]]
    explainability: Dict[str, Any]
    methodology_summary: str
    limitations: List[str]


class FlexiCreditDemoProfileSummary(BaseModel):
    """Summary of a synthetic Gig Worker or Student profile for Reviewer demonstration."""

    applicant_profile_id: UUID
    email: str
    applicant_segment: str
    gig_work_type: Optional[str]
    source_count: int
    latest_simulation_id: Optional[UUID]
    latest_affordability_id: Optional[UUID]
    is_synthetic_demo: bool = True


class FlexiCreditReviewerRunRequest(BaseModel):
    """Parameters for Reviewer-initiated synthetic demonstration analysis."""

    model_config = ConfigDict(extra="forbid")

    proposed_emi: Decimal = Field(default=Decimal("3500.00"), gt=Decimal("0"), le=Decimal("100000000.00"))
    essential_monthly_expenses: Optional[Decimal] = Field(default=Decimal("8000.00"), ge=Decimal("0"))
    discretionary_monthly_expenses: Optional[Decimal] = Field(default=Decimal("1500.00"), ge=Decimal("0"))
    existing_monthly_obligations: Optional[Decimal] = Field(default=Decimal("1000.00"), ge=Decimal("0"))
    liquid_reserves: Optional[Decimal] = Field(default=Decimal("12000.00"), ge=Decimal("0"))
    liquidity_as_of_date: Optional[date] = None
    horizon: str = Field(default="3_MONTHS")
    granularity: str = Field(default="MONTHLY")
    seed: int = Field(default=42, ge=0, le=2147483647)


class FlexiCreditReviewerRunResponse(BaseModel):
    """Result of Reviewer-initiated demonstration analysis."""

    was_newly_generated: bool
    simulation_run_id: UUID
    affordability_assessment_id: UUID
    comparison: FlexiCreditComparisonResponse
