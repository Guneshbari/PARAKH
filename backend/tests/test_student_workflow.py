"""Tests for CREDORA student financial profiling, assessment integrity (Milestone 9 & 10)."""
from datetime import date, timedelta
from decimal import Decimal
import uuid

import pytest
from app.assessment.student_engine import (
    EVIDENCE_INSUFFICIENT,
    EVIDENCE_LIMITED,
    EVIDENCE_SUFFICIENT,
    MAX_LIQUIDITY_EVIDENCE_AGE_DAYS,
    STUDENT_ENGINE_NAME,
    STUDENT_ENGINE_VERSION,
    assess_student_profile,
    classify_liquidity_freshness,
    compute_simple_repayment_estimate,
    compute_student_financial_summary,
    normalize_to_monthly,
)
from app.core.config import Settings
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
from app.models.user import UserRole
from app.services.exceptions import AuthorizationError
from app.services.student import StudentService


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


def _funding(sp_id, amount=10000, freq=FundingFrequency.MONTHLY, stype=FundingSourceType.SCHOLARSHIP,
             ver=VerificationStatus.UNVERIFIED, prov=EvidenceProvenance.SELF_DECLARED,
             is_active=True, end_date=None):
    return StudentFundingRecord(
        id=uuid.uuid4(),
        student_profile_id=sp_id,
        source_type=stype,
        provider_or_source="Test Provider",
        amount=Decimal(str(amount)),
        frequency=freq,
        evidence_provenance=prov,
        verification_status=ver,
        is_active=is_active,
        end_date=end_date,
    )


def _expense(sp_id, amount=5000, freq=FundingFrequency.MONTHLY, cat=ExpenseCategory.LIVING,
             ver=VerificationStatus.UNVERIFIED, prov=EvidenceProvenance.SELF_DECLARED,
             is_debt=False):
    return StudentExpenseRecord(
        id=uuid.uuid4(),
        student_profile_id=sp_id,
        category=cat,
        description="Test Expense",
        amount=Decimal(str(amount)),
        frequency=freq,
        is_debt_obligation=is_debt,
        evidence_provenance=prov,
        verification_status=ver,
    )


def _liquidity(sp_id, balance=24000, as_of_date=None,
               ver=VerificationStatus.UNVERIFIED, prov=EvidenceProvenance.SELF_DECLARED):
    return StudentLiquidityRecord(
        id=uuid.uuid4(),
        student_profile_id=sp_id,
        reserve_type=LiquidityType.SAVINGS,
        description="Savings Reserve",
        balance=Decimal(str(balance)),
        as_of_date=as_of_date,
        evidence_provenance=prov,
        verification_status=ver,
    )


# --- Frequency & Normalization ---

def test_frequency_normalization_rules():
    assert normalize_to_monthly(Decimal("1000"), FundingFrequency.MONTHLY) == Decimal("1000.00")
    assert normalize_to_monthly(Decimal("3000"), FundingFrequency.QUARTERLY) == Decimal("1000.00")
    assert normalize_to_monthly(Decimal("6000"), FundingFrequency.SEMESTER) == Decimal("1000.00")
    assert normalize_to_monthly(Decimal("12000"), FundingFrequency.ANNUAL) == Decimal("1000.00")
    assert normalize_to_monthly(Decimal("1000"), FundingFrequency.WEEKLY) == Decimal("4333.33")
    assert normalize_to_monthly(Decimal("50000"), FundingFrequency.ONE_TIME) == Decimal("0.00")


# --- Phase 2: Recurring Expense Sufficiency ---

def test_one_time_expense_only_returns_insufficient_evidence():
    sp = _make_profile()
    today = date(2026, 12, 20)
    funding = [_funding(sp.id, 12000, ver=VerificationStatus.VERIFIED, prov=EvidenceProvenance.INDEPENDENTLY_VERIFIED)]
    expenses = [_expense(sp.id, 4000, freq=FundingFrequency.ONE_TIME, ver=VerificationStatus.VERIFIED)]

    summary = compute_student_financial_summary(sp, funding, expenses, [], as_of=today)
    assert summary["eligible_expense_count"] == 1
    assert summary["eligible_recurring_expense_count"] == 0
    assert summary["has_eligible_recurring_expenses"] is False
    assert summary["total_monthly_expenses"] == Decimal("0.00")
    assert summary["one_time_expense_total"] == Decimal("4000.00")
    assert summary["evidence_sufficiency"] == EVIDENCE_INSUFFICIENT

    res = assess_student_profile(sp, funding, expenses, [], Decimal("12000"), 12, as_of=today)
    assert res.score is None
    assert res.risk_level == RiskLevel.INSUFFICIENT
    assert res.assessment_status == "INSUFFICIENT_EVIDENCE"


def test_mixed_one_time_and_recurring_expenses():
    sp = _make_profile()
    today = date(2026, 12, 20)
    funding = [_funding(sp.id, 15000)]
    expenses = [
        _expense(sp.id, 5000, freq=FundingFrequency.MONTHLY),
        _expense(sp.id, 9000, freq=FundingFrequency.ONE_TIME),
    ]
    summary = compute_student_financial_summary(sp, funding, expenses, [], as_of=today)
    assert summary["total_monthly_expenses"] == Decimal("5000.00")
    assert summary["one_time_expense_total"] == Decimal("9000.00")
    assert summary["eligible_recurring_expense_count"] == 1
    assert summary["has_eligible_recurring_expenses"] is True


# --- Phase 3: Category-Specific Verification Sufficiency ---

def test_category_specific_verification_policy():
    sp = _make_profile()
    today = date(2026, 12, 20)

    # Verified liquidity only -> LIMITED_EVIDENCE
    f_unv = [_funding(sp.id, 15000, ver=VerificationStatus.UNVERIFIED)]
    e_unv = [_expense(sp.id, 6000, ver=VerificationStatus.UNVERIFIED)]
    l_ver = [_liquidity(sp.id, 30000, as_of_date=today, ver=VerificationStatus.VERIFIED)]
    s1 = compute_student_financial_summary(sp, f_unv, e_unv, l_ver, as_of=today)
    assert s1["evidence_sufficiency"] == EVIDENCE_LIMITED
    assert s1["category_verification"]["funding"]["is_verified"] is False
    assert s1["category_verification"]["recurring_expenses"]["is_verified"] is False
    assert s1["category_verification"]["fresh_liquidity"]["is_verified"] is True

    # Verified funding only -> LIMITED_EVIDENCE
    f_ver = [_funding(sp.id, 15000, ver=VerificationStatus.VERIFIED)]
    s2 = compute_student_financial_summary(sp, f_ver, e_unv, l_ver, as_of=today)
    assert s2["evidence_sufficiency"] == EVIDENCE_LIMITED
    assert s2["category_verification"]["recurring_expenses"]["is_verified"] is False

    # All 3 categories verified -> SUFFICIENT_EVIDENCE
    e_ver = [_expense(sp.id, 6000, ver=VerificationStatus.VERIFIED)]
    s3 = compute_student_financial_summary(sp, f_ver, e_ver, l_ver, as_of=today)
    assert s3["evidence_sufficiency"] == EVIDENCE_SUFFICIENT

    # Expired verified funding does NOT satisfy funding verification
    f_exp = [_funding(sp.id, 15000, ver=VerificationStatus.VERIFIED, end_date=today - timedelta(days=1))]
    s4 = compute_student_financial_summary(sp, f_exp, e_ver, l_ver, as_of=today)
    assert s4["evidence_sufficiency"] == EVIDENCE_INSUFFICIENT
    assert s4["category_verification"]["funding"]["is_verified"] is False

    # Missing liquidity with verified funding + expenses -> LIMITED_EVIDENCE
    s5 = compute_student_financial_summary(sp, f_ver, e_ver, [], as_of=today)
    assert s5["evidence_sufficiency"] == EVIDENCE_LIMITED


# --- Phase 4: Liquidity Evidence Freshness ---

def test_liquidity_freshness_policy():
    sp = _make_profile()
    today = date(2026, 12, 20)
    stale_date = today - timedelta(days=MAX_LIQUIDITY_EVIDENCE_AGE_DAYS + 1)
    future_date = today + timedelta(days=10)

    assert classify_liquidity_freshness(today, today) == "FRESH"
    assert classify_liquidity_freshness(stale_date, today) == "STALE"
    assert classify_liquidity_freshness(None, today) == "MISSING_DATE"
    assert classify_liquidity_freshness(future_date, today) == "FUTURE_DATED"

    funding = [_funding(sp.id, 15000, ver=VerificationStatus.VERIFIED)]
    expenses = [_expense(sp.id, 5000, ver=VerificationStatus.VERIFIED)]
    liquidity = [
        _liquidity(sp.id, 50000, as_of_date=stale_date, ver=VerificationStatus.VERIFIED),
        _liquidity(sp.id, 40000, as_of_date=None, ver=VerificationStatus.VERIFIED),
        _liquidity(sp.id, 60000, as_of_date=future_date, ver=VerificationStatus.VERIFIED),
        _liquidity(sp.id, 10000, as_of_date=today, ver=VerificationStatus.UNVERIFIED),
    ]

    summary = compute_student_financial_summary(sp, funding, expenses, liquidity, as_of=today)
    assert summary["total_liquid_reserves"] == Decimal("10000.00")
    assert summary["stale_liquidity_count"] == 1
    assert summary["missing_date_liquidity_count"] == 1
    assert summary["future_dated_liquidity_count"] == 1
    assert summary["excluded_rejected_counts"]["liquidity"] == 0
    assert summary["liquidity_buffer_months"] == Decimal("2.00")
    # Verified stale/missing/future liquidity must NOT satisfy liquidity verification!
    assert summary["category_verification"]["fresh_liquidity"]["is_verified"] is False
    assert summary["evidence_sufficiency"] == EVIDENCE_LIMITED


# --- Rejected Records, Zero Earned Income, Repayment Estimate, Engine Version ---

def test_rejected_records_strictly_excluded_from_summary_and_assessment():
    sp = _make_profile()
    today = date(2026, 12, 20)
    funding = [_funding(sp.id, 20000, ver=VerificationStatus.REJECTED)]
    expenses = [_expense(sp.id, 5000, ver=VerificationStatus.REJECTED)]
    liquidity = [_liquidity(sp.id, 50000, as_of_date=today, ver=VerificationStatus.REJECTED)]

    summary = compute_student_financial_summary(sp, funding, expenses, liquidity, as_of=today)
    assert summary["total_monthly_recurring_support"] == Decimal("0.00")
    assert summary["total_monthly_expenses"] == Decimal("0.00")
    assert summary["total_liquid_reserves"] == Decimal("0.00")
    assert summary["excluded_rejected_counts"]["total"] == 3
    assert summary["evidence_sufficiency"] == EVIDENCE_INSUFFICIENT

    res = assess_student_profile(sp, funding, expenses, liquidity, Decimal("10000"), 12, as_of=today)
    assert res.score is None
    assert res.risk_level == RiskLevel.INSUFFICIENT


def test_zero_earned_income_remains_assessable():
    sp = _make_profile()
    today = date(2026, 12, 20)
    funding = [
        _funding(sp.id, 8000, stype=FundingSourceType.SCHOLARSHIP, ver=VerificationStatus.VERIFIED),
        _funding(sp.id, 7000, stype=FundingSourceType.FAMILY_SUPPORT),
    ]
    expenses = [_expense(sp.id, 8000)]
    liquidity = [_liquidity(sp.id, 32000, as_of_date=today)]

    res = assess_student_profile(sp, funding, expenses, liquidity, Decimal("24000"), 12, as_of=today)
    assert res.model_name == STUDENT_ENGINE_NAME
    assert res.model_version == STUDENT_ENGINE_VERSION
    assert res.score is not None and 300 <= res.score <= 850
    assert res.risk_probability is None
    assert res.explanation["is_experimental_index"] is True
    assert any("neutral" in lim.lower() for lim in res.explanation["limitations"])


def test_repayment_estimate_boundaries_and_disclaimer():
    est, months, note = compute_simple_repayment_estimate(Decimal("24000"), 12)
    assert est == Decimal("2000.00") and months == 12
    assert "excludes interest and fees" in note.lower()

    est_zero, months_zero, _ = compute_simple_repayment_estimate(Decimal("24000"), 0)
    assert est_zero is None and months_zero is None

    est_neg, _, _ = compute_simple_repayment_estimate(Decimal("24000"), -6)
    assert est_neg is None

    est_def, months_def, _ = compute_simple_repayment_estimate(Decimal("12000"), None)
    assert est_def == Decimal("1000.00") and months_def == 12


# --- Phase 5: Service-Layer Authorization ---

def test_service_layer_verification_rejects_missing_or_applicant_role():
    svc = StudentService(db=None)  # Fails before touching DB
    for bad_role in (None, UserRole.APPLICANT, "REVIEWER", "UNKNOWN"):
        try:
            svc._assert_reviewer_or_admin(bad_role)
            raise AssertionError(f"Expected AuthorizationError for role={bad_role!r}")
        except AuthorizationError:
            pass
    # Authorized roles pass
    svc._assert_reviewer_or_admin(UserRole.REVIEWER)
    svc._assert_reviewer_or_admin(UserRole.ADMIN)


# --- Phase 6: Production Config Validation ---

def test_production_config_validation():
    strong_secret = "S3cur3_Pr0d_K3y!_9876543210_ABCDEFGH"
    valid_db = "postgresql+psycopg://prod_user:Str0ngPass!@db.internal:5432/credora_prod"

    # Dev defaults allowed
    dev = Settings(APP_ENV="development")
    assert dev.APP_ENV == "development"

    # Production rejects default/short/repeated/predictable SECRET_KEY
    for bad_key in (
        "short",
        "a" * 40,
        "abc" * 14,
        "parakh-super-secret-key-change-in-production-0987654321",
        "my-super-secret-placeholder-key-for-prod",
        "correcthorsebatterystaple_password_1234",
        "qwertyuiopasdfghjklzxcvbnm1234567890",
    ):
        try:
            Settings(APP_ENV="production", SECRET_KEY=bad_key, DATABASE_URL=valid_db)
            raise AssertionError(f"Should have rejected weak secret: {bad_key!r}")
        except ValueError:
            pass

    # Production rejects missing or dev DATABASE_URL
    for bad_db in ("", "postgresql+psycopg://parakh:parakh_password@localhost:5432/parakh"):
        try:
            Settings(APP_ENV="production", SECRET_KEY=strong_secret, DATABASE_URL=bad_db)
            raise AssertionError("Should have rejected insecure prod DATABASE_URL")
        except ValueError:
            pass

    # Valid production config accepted
    prod = Settings(APP_ENV="production", SECRET_KEY=strong_secret, DATABASE_URL=valid_db)
    assert prod.APP_ENV == "production"
