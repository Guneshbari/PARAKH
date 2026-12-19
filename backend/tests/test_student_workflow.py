"""Tests for CREDORA student financial profiling, APIs, and assessment engine."""
from datetime import date, timedelta
from decimal import Decimal
import uuid

import pytest
from app.assessment.student_engine import (
    STUDENT_ENGINE_NAME,
    assess_student_profile,
    compute_student_financial_summary,
    normalize_to_monthly,
)
from app.models.assessment import RiskLevel
from app.models.student import (
    EvidenceProvenance,
    ExpenseCategory,
    FundingFrequency,
    FundingSourceType,
    LiquidityType,
    StudentExpenseRecord,
    StudentFundingRecord,
    StudentLiquidityRecord,
    StudentProfile,
    VerificationStatus,
)


def _make_profile(**kwargs) -> StudentProfile:
    defaults = dict(
        id=uuid.uuid4(),
        applicant_profile_id=uuid.uuid4(),
        institution_name="National Institute of Technology",
        institution_type="UNIVERSITY",
        course_or_programme="Computer Science",
        degree="B.Tech",
        academic_year=3,
        semester=6,
        enrolment_status="ENROLLED",
        city="Pune",
    )
    defaults.update(kwargs)
    return StudentProfile(**defaults)


def test_frequency_normalization_rules():
    assert normalize_to_monthly(Decimal("1000"), FundingFrequency.MONTHLY) == Decimal("1000.00")
    assert normalize_to_monthly(Decimal("3000"), FundingFrequency.QUARTERLY) == Decimal("1000.00")
    assert normalize_to_monthly(Decimal("6000"), FundingFrequency.SEMESTER) == Decimal("1000.00")
    assert normalize_to_monthly(Decimal("12000"), FundingFrequency.ANNUAL) == Decimal("1000.00")
    assert normalize_to_monthly(Decimal("1000"), FundingFrequency.WEEKLY) == Decimal("4333.33")
    # One-time awards MUST NEVER be counted as recurring monthly income
    assert normalize_to_monthly(Decimal("50000"), FundingFrequency.ONE_TIME) == Decimal("0.00")


def test_student_summary_separates_income_support_and_savings():
    sp = _make_profile()
    today = date.today()
    funding = [
        StudentFundingRecord(
            id=uuid.uuid4(),
            student_profile_id=sp.id,
            source_type=FundingSourceType.SCHOLARSHIP,
            provider_or_source="State Merit Scholarship",
            amount=Decimal("24000"),
            frequency=FundingFrequency.SEMESTER,  # 4000/mo
            evidence_provenance=EvidenceProvenance.DOCUMENT_UPLOADED,
            verification_status=VerificationStatus.UNVERIFIED,
            is_active=True,
        ),
        StudentFundingRecord(
            id=uuid.uuid4(),
            student_profile_id=sp.id,
            source_type=FundingSourceType.FAMILY_SUPPORT,
            provider_or_source="Family Allowance",
            amount=Decimal("6000"),
            frequency=FundingFrequency.MONTHLY,
            evidence_provenance=EvidenceProvenance.SELF_DECLARED,
            verification_status=VerificationStatus.UNVERIFIED,
            is_active=True,
        ),
        StudentFundingRecord(
            id=uuid.uuid4(),
            student_profile_id=sp.id,
            source_type=FundingSourceType.GRANT,
            provider_or_source="One-time Equipment Grant",
            amount=Decimal("15000"),
            frequency=FundingFrequency.ONE_TIME,
            evidence_provenance=EvidenceProvenance.DOCUMENT_UPLOADED,
            verification_status=VerificationStatus.UNVERIFIED,
            is_active=True,
        ),
        StudentFundingRecord(
            id=uuid.uuid4(),
            student_profile_id=sp.id,
            source_type=FundingSourceType.PART_TIME_INCOME,
            provider_or_source="Ended Tutor Role",
            amount=Decimal("5000"),
            frequency=FundingFrequency.MONTHLY,
            end_date=today - timedelta(days=5),
            evidence_provenance=EvidenceProvenance.SELF_DECLARED,
            verification_status=VerificationStatus.UNVERIFIED,
            is_active=True,
        ),
    ]
    expenses = [
        StudentExpenseRecord(
            id=uuid.uuid4(),
            student_profile_id=sp.id,
            category=ExpenseCategory.LIVING,
            description="Hostel",
            amount=Decimal("5000"),
            frequency=FundingFrequency.MONTHLY,
            is_debt_obligation=False,
            evidence_provenance=EvidenceProvenance.SELF_DECLARED,
            verification_status=VerificationStatus.UNVERIFIED,
        ),
        StudentExpenseRecord(
            id=uuid.uuid4(),
            student_profile_id=sp.id,
            category=ExpenseCategory.LOAN_REPAYMENT,
            description="Existing Education Loan",
            amount=Decimal("1000"),
            frequency=FundingFrequency.MONTHLY,
            is_debt_obligation=True,
            evidence_provenance=EvidenceProvenance.SELF_DECLARED,
            verification_status=VerificationStatus.UNVERIFIED,
        ),
    ]
    liquidity = [
        StudentLiquidityRecord(
            id=uuid.uuid4(),
            student_profile_id=sp.id,
            reserve_type=LiquidityType.SAVINGS,
            description="Savings Account",
            balance=Decimal("24000"),
            evidence_provenance=EvidenceProvenance.SELF_DECLARED,
            verification_status=VerificationStatus.UNVERIFIED,
        )
    ]

    summary = compute_student_financial_summary(sp, funding, expenses, liquidity, as_of=today)

    # Ended role and one-time grant excluded from recurring monthly income
    assert summary["earned_monthly_income"] == Decimal("0.00")
    assert summary["scholarship_and_grant_monthly"] == Decimal("4000.00")
    assert summary["recurring_family_support"] == Decimal("6000.00")
    assert summary["total_monthly_recurring_support"] == Decimal("10000.00")
    assert summary["one_time_funding_total"] == Decimal("15000.00")
    # Savings NEVER counted in recurring support
    assert summary["total_liquid_reserves"] == Decimal("24000.00")
    assert summary["total_monthly_expenses"] == Decimal("6000.00")
    assert summary["monthly_debt_obligations"] == Decimal("1000.00")
    assert summary["monthly_disposable_funds"] == Decimal("4000.00")
    assert summary["obligation_ratio"] == Decimal("0.1000")
    assert summary["liquidity_buffer_months"] == Decimal("4.00")
    assert summary["active_funding_source_count"] == 2
    assert summary["provenance_breakdown"]["INDEPENDENTLY_VERIFIED"] == 0


def test_student_assessment_insufficient_evidence_returns_no_score():
    sp = _make_profile()
    result = assess_student_profile(
        student_profile=sp,
        funding_records=[],
        expense_records=[],
        liquidity_records=[],
        requested_loan_amount=Decimal("25000"),
        preferred_repayment_period=12,
    )
    assert result.risk_level == RiskLevel.INSUFFICIENT
    assert result.score is None
    assert result.assessment_status == "INSUFFICIENT_EVIDENCE"
    assert result.model_name == STUDENT_ENGINE_NAME
    assert result.explanation["applicant_segment"] == "STUDENT"


def test_student_assessment_supports_zero_earned_income_with_recurring_support():
    sp = _make_profile()
    funding = [
        StudentFundingRecord(
            id=uuid.uuid4(),
            student_profile_id=sp.id,
            source_type=FundingSourceType.SCHOLARSHIP,
            provider_or_source="Merit Scholarship",
            amount=Decimal("8000"),
            frequency=FundingFrequency.MONTHLY,
            expected_continuity="HIGH",
            evidence_provenance=EvidenceProvenance.DOCUMENT_UPLOADED,
            verification_status=VerificationStatus.UNVERIFIED,
            is_active=True,
        ),
        StudentFundingRecord(
            id=uuid.uuid4(),
            student_profile_id=sp.id,
            source_type=FundingSourceType.FAMILY_SUPPORT,
            provider_or_source="Monthly Family Allowance",
            amount=Decimal("7000"),
            frequency=FundingFrequency.MONTHLY,
            expected_continuity="MEDIUM",
            evidence_provenance=EvidenceProvenance.SELF_DECLARED,
            verification_status=VerificationStatus.UNVERIFIED,
            is_active=True,
        ),
    ]
    expenses = [
        StudentExpenseRecord(
            id=uuid.uuid4(),
            student_profile_id=sp.id,
            category=ExpenseCategory.LIVING,
            description="Rent & meals",
            amount=Decimal("8000"),
            frequency=FundingFrequency.MONTHLY,
            is_debt_obligation=False,
            evidence_provenance=EvidenceProvenance.SELF_DECLARED,
            verification_status=VerificationStatus.UNVERIFIED,
        )
    ]
    liquidity = [
        StudentLiquidityRecord(
            id=uuid.uuid4(),
            student_profile_id=sp.id,
            reserve_type=LiquidityType.SAVINGS,
            description="Savings",
            balance=Decimal("32000"),
            evidence_provenance=EvidenceProvenance.SELF_DECLARED,
            verification_status=VerificationStatus.UNVERIFIED,
        )
    ]

    result = assess_student_profile(
        student_profile=sp,
        funding_records=funding,
        expense_records=expenses,
        liquidity_records=liquidity,
        requested_loan_amount=Decimal("24000"),
        preferred_repayment_period=12,
    )
    assert result.risk_level in (RiskLevel.LOWER, RiskLevel.MODERATE)
    assert result.score is not None and 300 <= result.score <= 850
    assert result.assessment_status == "COMPLETED"
    assert result.model_name == STUDENT_ENGINE_NAME
    assert any("neutral" in lim.lower() for lim in result.explanation["limitations"])
