"""Pydantic schemas for student profile, financial records, and summary."""
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.student import (
    EvidenceProvenance,
    ExpenseCategory,
    FundingFrequency,
    FundingSourceType,
    LiquidityType,
    VerificationStatus,
)


# ---------------------------------------------------------------------------
# Student Academic Profile Schemas
# ---------------------------------------------------------------------------

class StudentProfileBase(BaseModel):
    institution_name: str = Field(..., min_length=2, max_length=255)
    institution_type: Optional[str] = Field(None, max_length=100)
    course_or_programme: str = Field(..., min_length=2, max_length=255)
    degree: Optional[str] = Field(None, max_length=120)
    academic_year: Optional[int] = Field(None, ge=1, le=10)
    semester: Optional[int] = Field(None, ge=1, le=20)
    enrolment_status: str = Field(default="ENROLLED", min_length=2, max_length=50)
    expected_graduation_date: Optional[date] = None
    city: Optional[str] = Field(None, max_length=120)
    expected_repayment_source: Optional[str] = Field(None, max_length=255)


class StudentProfileCreate(StudentProfileBase):
    applicant_profile_id: Optional[UUID] = None


class StudentProfileUpdate(BaseModel):
    institution_name: Optional[str] = Field(None, min_length=2, max_length=255)
    institution_type: Optional[str] = Field(None, max_length=100)
    course_or_programme: Optional[str] = Field(None, min_length=2, max_length=255)
    degree: Optional[str] = Field(None, max_length=120)
    academic_year: Optional[int] = Field(None, ge=1, le=10)
    semester: Optional[int] = Field(None, ge=1, le=20)
    enrolment_status: Optional[str] = Field(None, min_length=2, max_length=50)
    expected_graduation_date: Optional[date] = None
    city: Optional[str] = Field(None, max_length=120)
    expected_repayment_source: Optional[str] = Field(None, max_length=255)


class StudentProfileResponse(StudentProfileBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    applicant_profile_id: UUID
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Funding Record Schemas
# ---------------------------------------------------------------------------

MAX_MONETARY_AMOUNT = Decimal("9999999999.99")  # Matches PostgreSQL Numeric(12, 2)


class StudentFundingRecordBase(BaseModel):
    source_type: FundingSourceType
    provider_or_source: str = Field(..., min_length=2, max_length=255)
    support_category: Optional[str] = Field(None, max_length=120)
    amount: Decimal = Field(
        ..., gt=0, le=MAX_MONETARY_AMOUNT, description="Funding amount (strictly positive)"
    )
    frequency: FundingFrequency = Field(default=FundingFrequency.MONTHLY)
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    payment_status: Optional[str] = Field(None, max_length=50)
    payment_regularity: Optional[str] = Field(None, max_length=50)
    expected_continuity: Optional[str] = Field(None, max_length=50)
    evidence_reference: Optional[str] = Field(None, max_length=500)
    evidence_provenance: EvidenceProvenance = Field(default=EvidenceProvenance.SELF_DECLARED)
    is_active: bool = Field(default=True)

    @model_validator(mode="after")
    def validate_dates(self) -> "StudentFundingRecordBase":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date cannot be earlier than start_date.")
        return self


class StudentFundingRecordCreate(StudentFundingRecordBase):
    pass


class StudentFundingRecordUpdate(BaseModel):
    source_type: Optional[FundingSourceType] = None
    provider_or_source: Optional[str] = Field(None, min_length=2, max_length=255)
    support_category: Optional[str] = Field(None, max_length=120)
    amount: Optional[Decimal] = Field(None, gt=0, le=MAX_MONETARY_AMOUNT)
    frequency: Optional[FundingFrequency] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    payment_status: Optional[str] = Field(None, max_length=50)
    payment_regularity: Optional[str] = Field(None, max_length=50)
    expected_continuity: Optional[str] = Field(None, max_length=50)
    evidence_reference: Optional[str] = Field(None, max_length=500)
    evidence_provenance: Optional[EvidenceProvenance] = None
    is_active: Optional[bool] = None

    @model_validator(mode="after")
    def validate_dates(self) -> "StudentFundingRecordUpdate":
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValueError("end_date cannot be earlier than start_date.")
        return self


class StudentFundingRecordResponse(StudentFundingRecordBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    student_profile_id: UUID
    verification_status: VerificationStatus
    reviewer_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Expense & Obligation Record Schemas
# ---------------------------------------------------------------------------

class StudentExpenseRecordBase(BaseModel):
    category: ExpenseCategory
    description: str = Field(..., min_length=2, max_length=255)
    amount: Decimal = Field(
        ..., ge=0, le=MAX_MONETARY_AMOUNT, description="Expense amount (>= 0)"
    )
    frequency: FundingFrequency = Field(default=FundingFrequency.MONTHLY)
    is_debt_obligation: bool = Field(default=False)
    evidence_reference: Optional[str] = Field(None, max_length=500)
    evidence_provenance: EvidenceProvenance = Field(default=EvidenceProvenance.SELF_DECLARED)


class StudentExpenseRecordCreate(StudentExpenseRecordBase):
    pass


class StudentExpenseRecordUpdate(BaseModel):
    category: Optional[ExpenseCategory] = None
    description: Optional[str] = Field(None, min_length=2, max_length=255)
    amount: Optional[Decimal] = Field(None, ge=0, le=MAX_MONETARY_AMOUNT)
    frequency: Optional[FundingFrequency] = None
    is_debt_obligation: Optional[bool] = None
    evidence_reference: Optional[str] = Field(None, max_length=500)
    evidence_provenance: Optional[EvidenceProvenance] = None


class StudentExpenseRecordResponse(StudentExpenseRecordBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    student_profile_id: UUID
    verification_status: VerificationStatus
    reviewer_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Liquidity / Savings Record Schemas
# ---------------------------------------------------------------------------

class StudentLiquidityRecordBase(BaseModel):
    reserve_type: LiquidityType = Field(default=LiquidityType.SAVINGS)
    description: str = Field(..., min_length=2, max_length=255)
    balance: Decimal = Field(
        ..., ge=0, le=MAX_MONETARY_AMOUNT, description="Current liquid balance (>= 0)"
    )
    as_of_date: Optional[date] = None
    evidence_reference: Optional[str] = Field(None, max_length=500)
    evidence_provenance: EvidenceProvenance = Field(default=EvidenceProvenance.SELF_DECLARED)


class StudentLiquidityRecordCreate(StudentLiquidityRecordBase):
    pass


class StudentLiquidityRecordUpdate(BaseModel):
    reserve_type: Optional[LiquidityType] = None
    description: Optional[str] = Field(None, min_length=2, max_length=255)
    balance: Optional[Decimal] = Field(None, ge=0, le=MAX_MONETARY_AMOUNT)
    as_of_date: Optional[date] = None
    evidence_reference: Optional[str] = Field(None, max_length=500)
    evidence_provenance: Optional[EvidenceProvenance] = None


class StudentLiquidityRecordResponse(StudentLiquidityRecordBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    student_profile_id: UUID
    verification_status: VerificationStatus
    reviewer_notes: Optional[str] = None
    created_at: datetime
    updated_at: datetime


# ---------------------------------------------------------------------------
# Reviewer Verification Update Schema
# ---------------------------------------------------------------------------

class RecordVerificationUpdate(BaseModel):
    verification_status: VerificationStatus
    reviewer_notes: Optional[str] = Field(None, max_length=2000)


# ---------------------------------------------------------------------------
# Student Financial Summary & Dossier Schemas
# ---------------------------------------------------------------------------

class StudentFinancialSummary(BaseModel):
    """Deterministic monthly financial summary computed from student records."""

    student_profile_id: UUID
    total_monthly_recurring_support: Decimal
    earned_monthly_income: Decimal
    scholarship_and_grant_monthly: Decimal
    recurring_family_support: Decimal
    other_recurring_support: Decimal
    one_time_funding_total: Decimal
    one_time_expense_total: Decimal = Decimal("0.00")
    total_monthly_expenses: Decimal
    monthly_living_expenses: Decimal
    monthly_education_expenses: Decimal
    monthly_debt_obligations: Decimal
    monthly_disposable_funds: Decimal
    total_liquid_reserves: Decimal
    reference_date: Optional[str] = None
    max_liquidity_age_days: int = 90
    expense_coverage_ratio: Optional[Decimal] = None
    obligation_ratio: Optional[Decimal] = None
    liquidity_buffer_months: Optional[Decimal] = None
    funding_source_concentration: Optional[Decimal] = None
    active_funding_source_count: int
    eligible_expense_count: int = 0
    eligible_recurring_expense_count: int = 0
    evidence_completeness_score: Decimal
    evidence_sufficiency: str = "INSUFFICIENT_EVIDENCE"
    has_eligible_expenses: bool = False
    has_eligible_recurring_expenses: bool = False
    has_eligible_liquidity: bool = False
    stale_liquidity_count: int = 0
    missing_date_liquidity_count: int = 0
    future_dated_liquidity_count: int = 0
    category_verification: Dict[str, Any] = Field(default_factory=dict)
    provenance_breakdown: Dict[str, int]
    verification_breakdown: Dict[str, int] = Field(default_factory=dict)
    excluded_rejected_counts: Dict[str, int] = Field(default_factory=dict)
    missing_information: List[str]
    profile_completion_percent: int


class StudentDossierResponse(BaseModel):
    """Unified student dossier for authorized applicants, reviewers, and admins."""

    applicant_profile_id: UUID
    user_id: UUID
    applicant_segment: str
    student_profile: StudentProfileResponse
    funding_records: List[StudentFundingRecordResponse]
    expense_records: List[StudentExpenseRecordResponse]
    liquidity_records: List[StudentLiquidityRecordResponse]
    financial_summary: StudentFinancialSummary
