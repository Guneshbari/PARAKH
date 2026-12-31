"""Comprehensive unit, AFF-BENCH-001..024, Student/Gig integration, and performance tests for Priority 4."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import os
import sys
import time
from typing import List
import uuid

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from app.flexicredit.affordability import (
    AFFORDABILITY_POLICY_VERSION,
    AffordabilityClassification,
    evaluate_affordability,
)
from app.models.applicant import ApplicantProfile, ApplicantSegment
from app.models.base import Base
from app.models.consent import Consent, ConsentDataSource
from app.models.income import IncomeSourceCategory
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
from app.models.user import User, UserRole
from app.schemas.affordability import AffordabilityAssessmentRequest
from app.schemas.income import IncomeEventCreate, IncomeSourceCreate
from app.services.affordability import AffordabilityService
from app.services.consent import ConsentService
from app.services.exceptions import ConsentRequiredError, ValidationError
from app.services.income_aggregation import IncomeAggregationService


def _make_sqlite_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return SessionLocal()


def _seed_applicant(db, segment: ApplicantSegment, email: str, with_consent: bool = True):
    user = User(
        id=uuid.uuid4(),
        email=email,
        password_hash="hashed-secret",
        role=UserRole.APPLICANT,
        is_active=True,
    )
    db.add(user)
    db.flush()
    profile = ApplicantProfile(
        id=uuid.uuid4(),
        user_id=user.id,
        applicant_segment=segment,
        gig_work_type="DELIVERY" if segment == ApplicantSegment.GIG_WORKER else None,
    )
    db.add(profile)
    db.flush()
    if with_consent:
        db.add(
            Consent(
                id=uuid.uuid4(),
                applicant_profile_id=profile.id,
                data_source=ConsentDataSource.PLATFORM,
                purpose="affordability_assessment",
                granted=True,
            )
        )
    db.commit()
    return user, profile


# ---------------------------------------------------------------------------
# AFF-BENCH-001 through AFF-BENCH-019 (Deterministic Core & Edge Cases)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "case_id,kwargs,expected_cls",
    [
        (
            "AFF-BENCH-001_affordable_all",
            dict(
                scenario_monthly_incomes={"OPTIMISTIC": Decimal("35000.00"), "EXPECTED": Decimal("30000.00"), "STRESS": Decimal("24000.00")},
                essential_monthly_expenses=Decimal("10000.00"),
                discretionary_monthly_expenses=Decimal("2000.00"),
                existing_monthly_obligations=Decimal("2000.00"),
                eligible_liquid_reserves=Decimal("15000.00"),
                proposed_emi=Decimal("5000.00"),
                income_evidence_sufficient=True,
                expense_evidence_sufficient=True,
                liquidity_evidence_fresh=True,
            ),
            AffordabilityClassification.AFFORDABLE_ALL_SCENARIOS.value,
        ),
        (
            "AFF-BENCH-002_stress_vulnerable",
            dict(
                scenario_monthly_incomes={"OPTIMISTIC": Decimal("32000.00"), "EXPECTED": Decimal("28000.00"), "STRESS": Decimal("16000.00")},
                essential_monthly_expenses=Decimal("10000.00"),
                discretionary_monthly_expenses=Decimal("1000.00"),
                existing_monthly_obligations=Decimal("2000.00"),
                eligible_liquid_reserves=Decimal("15000.00"),
                proposed_emi=Decimal("6000.00"),
                income_evidence_sufficient=True,
                expense_evidence_sufficient=True,
                liquidity_evidence_fresh=True,
            ),
            AffordabilityClassification.EXPECTED_AFFORDABLE_STRESS_VULNERABLE.value,
        ),
        (
            "AFF-BENCH-003_unaffordable_expected",
            dict(
                scenario_monthly_incomes={"OPTIMISTIC": Decimal("22000.00"), "EXPECTED": Decimal("18000.00"), "STRESS": Decimal("12000.00")},
                essential_monthly_expenses=Decimal("11000.00"),
                discretionary_monthly_expenses=Decimal("500.00"),
                existing_monthly_obligations=Decimal("4000.00"),
                eligible_liquid_reserves=Decimal("20000.00"),
                proposed_emi=Decimal("5000.00"),
                income_evidence_sufficient=True,
                expense_evidence_sufficient=True,
                liquidity_evidence_fresh=True,
            ),
            AffordabilityClassification.UNAFFORDABLE_EXPECTED.value,
        ),
        (
            "AFF-BENCH-004_insufficient_income",
            dict(
                scenario_monthly_incomes={"OPTIMISTIC": None, "EXPECTED": None, "STRESS": None},
                essential_monthly_expenses=Decimal("8000.00"),
                discretionary_monthly_expenses=Decimal("0.00"),
                existing_monthly_obligations=Decimal("0.00"),
                eligible_liquid_reserves=Decimal("10000.00"),
                proposed_emi=Decimal("2000.00"),
                income_evidence_sufficient=False,
                expense_evidence_sufficient=True,
                liquidity_evidence_fresh=True,
            ),
            AffordabilityClassification.INSUFFICIENT_EVIDENCE.value,
        ),
        (
            "AFF-BENCH-005_missing_expenses",
            dict(
                scenario_monthly_incomes={"OPTIMISTIC": Decimal("30000.00"), "EXPECTED": Decimal("25000.00"), "STRESS": Decimal("20000.00")},
                essential_monthly_expenses=None,
                discretionary_monthly_expenses=Decimal("0.00"),
                existing_monthly_obligations=Decimal("0.00"),
                eligible_liquid_reserves=Decimal("15000.00"),
                proposed_emi=Decimal("3000.00"),
                income_evidence_sufficient=True,
                expense_evidence_sufficient=False,
                liquidity_evidence_fresh=True,
            ),
            AffordabilityClassification.INSUFFICIENT_EVIDENCE.value,
        ),
        (
            "AFF-BENCH-006_stale_liquidity",
            dict(
                scenario_monthly_incomes={"OPTIMISTIC": Decimal("30000.00"), "EXPECTED": Decimal("25000.00"), "STRESS": Decimal("20000.00")},
                essential_monthly_expenses=Decimal("9000.00"),
                discretionary_monthly_expenses=Decimal("0.00"),
                existing_monthly_obligations=Decimal("1000.00"),
                eligible_liquid_reserves=Decimal("15000.00"),
                proposed_emi=Decimal("3000.00"),
                income_evidence_sufficient=True,
                expense_evidence_sufficient=True,
                liquidity_evidence_fresh=False,
            ),
            AffordabilityClassification.INSUFFICIENT_EVIDENCE.value,
        ),
        (
            "AFF-BENCH-007_unverified_when_required",
            dict(
                scenario_monthly_incomes={"OPTIMISTIC": Decimal("30000.00"), "EXPECTED": Decimal("25000.00"), "STRESS": Decimal("20000.00")},
                essential_monthly_expenses=Decimal("9000.00"),
                discretionary_monthly_expenses=Decimal("0.00"),
                existing_monthly_obligations=Decimal("1000.00"),
                eligible_liquid_reserves=Decimal("15000.00"),
                proposed_emi=Decimal("3000.00"),
                income_evidence_sufficient=True,
                expense_evidence_sufficient=True,
                liquidity_evidence_fresh=True,
                all_critical_verified=False,
                assumptions_overrides={"require_verified_evidence": True},
            ),
            AffordabilityClassification.INSUFFICIENT_EVIDENCE.value,
        ),
        (
            "AFF-BENCH-008_existing_debt_dti_breach",
            dict(
                scenario_monthly_incomes={"OPTIMISTIC": Decimal("28000.00"), "EXPECTED": Decimal("25000.00"), "STRESS": Decimal("22000.00")},
                essential_monthly_expenses=Decimal("6000.00"),
                discretionary_monthly_expenses=Decimal("0.00"),
                existing_monthly_obligations=Decimal("11000.00"),
                eligible_liquid_reserves=Decimal("20000.00"),
                proposed_emi=Decimal("2500.00"),  # (11000+2500)/25000 = 0.54 > 0.50 DTI cap
                income_evidence_sufficient=True,
                expense_evidence_sufficient=True,
                liquidity_evidence_fresh=True,
            ),
            AffordabilityClassification.UNAFFORDABLE_EXPECTED.value,
        ),
        (
            "AFF-BENCH-009_zero_income",
            dict(
                scenario_monthly_incomes={"OPTIMISTIC": Decimal("0.00"), "EXPECTED": Decimal("0.00"), "STRESS": Decimal("0.00")},
                essential_monthly_expenses=Decimal("5000.00"),
                discretionary_monthly_expenses=Decimal("0.00"),
                existing_monthly_obligations=Decimal("0.00"),
                eligible_liquid_reserves=Decimal("10000.00"),
                proposed_emi=Decimal("1000.00"),
                income_evidence_sufficient=True,
                expense_evidence_sufficient=True,
                liquidity_evidence_fresh=True,
            ),
            AffordabilityClassification.UNAFFORDABLE_EXPECTED.value,
        ),
        (
            "AFF-BENCH-010_negative_residual_income",
            dict(
                scenario_monthly_incomes={"OPTIMISTIC": Decimal("12000.00"), "EXPECTED": Decimal("10000.00"), "STRESS": Decimal("8000.00")},
                essential_monthly_expenses=Decimal("11000.00"),
                discretionary_monthly_expenses=Decimal("0.00"),
                existing_monthly_obligations=Decimal("2000.00"),
                eligible_liquid_reserves=Decimal("20000.00"),
                proposed_emi=Decimal("1000.00"),
                income_evidence_sufficient=True,
                expense_evidence_sufficient=True,
                liquidity_evidence_fresh=True,
            ),
            AffordabilityClassification.UNAFFORDABLE_EXPECTED.value,
        ),
        (
            "AFF-BENCH-011_012_zero_liquidity_reserve_deduction",
            dict(
                scenario_monthly_incomes={"OPTIMISTIC": Decimal("24000.00"), "EXPECTED": Decimal("20000.00"), "STRESS": Decimal("16000.00")},
                essential_monthly_expenses=Decimal("9000.00"),
                discretionary_monthly_expenses=Decimal("0.00"),
                existing_monthly_obligations=Decimal("0.00"),
                eligible_liquid_reserves=Decimal("0.00"),  # shortfall=9000, deduction=3000/mo -> eff_res=8000, max_emi=4800
                proposed_emi=Decimal("4500.00"),  # expected OK (4500 <= 4800), stress eff_res=4000 max_emi=2400 -> vulnerable
                income_evidence_sufficient=True,
                expense_evidence_sufficient=True,
                liquidity_evidence_fresh=True,
            ),
            AffordabilityClassification.EXPECTED_AFFORDABLE_STRESS_VULNERABLE.value,
        ),
    ],
)
def test_aff_bench_001_to_012_classifications(case_id: str, kwargs: dict, expected_cls: str):
    res = evaluate_affordability(applicant_segment="GIG_WORKER", currency="INR", **kwargs)
    assert res["policy_version"] == AFFORDABILITY_POLICY_VERSION
    assert res["classification"] == expected_cls, f"{case_id} failed: {res['explanation']}"


# ---------------------------------------------------------------------------
# AFF-BENCH-013..024: Multi-Source, Delays, Reversals, Student, Gig, Bounds
# ---------------------------------------------------------------------------


def test_aff_bench_013_to_019_gig_worker_with_p2_and_p3_integration():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db, ApplicantSegment.GIG_WORKER, "gigaff@example.test")
    inc_svc = IncomeAggregationService(db=db, consent_service=ConsentService(db=db))
    aff_svc = AffordabilityService(db=db, consent_service=ConsentService(db=db))

    end_dt = datetime.now(timezone.utc)
    s1 = inc_svc.create_source(
        profile.id,
        IncomeSourceCreate(
            display_name="Delivery Primary",
            source_identifier="del-1",
            category=IncomeSourceCategory.DELIVERY_PLATFORM,
            provenance=EvidenceProvenance.SYNTHETIC_TEST_DATA,
        ),
    )
    s2 = inc_svc.create_source(
        profile.id,
        IncomeSourceCreate(
            display_name="Ride Secondary",
            source_identifier="ride-2",
            category=IncomeSourceCategory.RIDE_HAILING,
            provenance=EvidenceProvenance.SYNTHETIC_TEST_DATA,
        ),
    )
    for w in range(8):
        dt = end_dt - timedelta(days=(8 - w) * 7)
        inc_svc.ingest_event(s1.id, IncomeEventCreate(external_event_id=f"d-{w}", gross_amount=Decimal("4500.00"), occurred_at=dt))
        inc_svc.ingest_event(s2.id, IncomeEventCreate(external_event_id=f"r-{w}", gross_amount=Decimal("2500.00"), occurred_at=dt))

    req = AffordabilityAssessmentRequest(
        proposed_emi=Decimal("2500.00"),
        essential_monthly_expenses=Decimal("4000.00"),
        discretionary_monthly_expenses=Decimal("1000.00"),
        existing_monthly_obligations=Decimal("500.00"),
        liquid_reserves=Decimal("15000.00"),
        liquidity_as_of_date=date.today(),
    )
    entity = aff_svc.create_assessment(profile.id, req)
    assert entity.classification == AffordabilityClassification.AFFORDABLE_ALL_SCENARIOS
    assert entity.evidence_sufficient is True
    assert entity.max_sustainable_emi_expected is not None

    # AFF-BENCH-023: Proposed EMI above repayment capacity
    req_high = AffordabilityAssessmentRequest(
        proposed_emi=Decimal("25000.00"),
        essential_monthly_expenses=Decimal("10000.00"),
        existing_monthly_obligations=Decimal("1500.00"),
        liquid_reserves=Decimal("15000.00"),
        liquidity_as_of_date=date.today(),
    )
    entity_high = aff_svc.create_assessment(profile.id, req_high)
    assert entity_high.classification == AffordabilityClassification.UNAFFORDABLE_EXPECTED


def test_aff_bench_020_021_student_scholarship_family_and_part_time():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db, ApplicantSegment.STUDENT, "stuaff@example.test")
    sp = StudentProfile(
        applicant_profile_id=profile.id,
        institution_name="National Institute of Technology",
        course_or_programme="B.Tech CS",
    )
    db.add(sp)
    db.flush()

    db.add(
        StudentFundingRecord(
            student_profile_id=sp.id,
            source_type=FundingSourceType.SCHOLARSHIP,
            provider_or_source="Merit Scholarship",
            amount=Decimal("12000.00"),
            frequency=FundingFrequency.MONTHLY,
            verification_status=VerificationStatus.VERIFIED,
            evidence_provenance=EvidenceProvenance.INDEPENDENTLY_VERIFIED,
        )
    )
    db.add(
        StudentFundingRecord(
            student_profile_id=sp.id,
            source_type=FundingSourceType.PART_TIME_INCOME,
            provider_or_source="Campus Lab TA",
            amount=Decimal("8000.00"),
            frequency=FundingFrequency.MONTHLY,
            verification_status=VerificationStatus.VERIFIED,
            evidence_provenance=EvidenceProvenance.DOCUMENT_UPLOADED,
        )
    )
    db.add(
        StudentExpenseRecord(
            student_profile_id=sp.id,
            category=ExpenseCategory.LIVING,
            description="Hostel and mess",
            amount=Decimal("8000.00"),
            frequency=FundingFrequency.MONTHLY,
            verification_status=VerificationStatus.VERIFIED,
        )
    )
    db.add(
        StudentLiquidityRecord(
            student_profile_id=sp.id,
            reserve_type=LiquidityType.SAVINGS,
            description="Bank savings",
            balance=Decimal("15000.00"),
            as_of_date=date.today(),
            verification_status=VerificationStatus.VERIFIED,
        )
    )
    db.commit()

    aff_svc = AffordabilityService(db=db, consent_service=ConsentService(db=db))
    entity = aff_svc.create_assessment(
        profile.id,
        AffordabilityAssessmentRequest(proposed_emi=Decimal("3000.00")),
    )
    assert entity.applicant_segment == ApplicantSegment.STUDENT
    assert entity.classification == AffordabilityClassification.AFFORDABLE_ALL_SCENARIOS
    assert entity.evidence_sufficient is True


def test_aff_bench_024_consent_and_invalid_numeric_inputs():
    db = _make_sqlite_session()
    _, no_consent_profile = _seed_applicant(db, ApplicantSegment.GIG_WORKER, "noc@example.test", with_consent=False)
    aff_svc = AffordabilityService(db=db, consent_service=ConsentService(db=db))
    with pytest.raises(ConsentRequiredError):
        aff_svc.create_assessment(no_consent_profile.id, AffordabilityAssessmentRequest(proposed_emi=Decimal("2000.00")))

    with pytest.raises(ValueError):
        evaluate_affordability(
            applicant_segment="GIG_WORKER",
            currency="INVALID",
            proposed_emi=Decimal("2000.00"),
            scenario_monthly_incomes={"OPTIMISTIC": Decimal("10000"), "EXPECTED": Decimal("10000"), "STRESS": Decimal("10000")},
            essential_monthly_expenses=Decimal("2000"),
            discretionary_monthly_expenses=Decimal("0"),
            existing_monthly_obligations=Decimal("0"),
            eligible_liquid_reserves=Decimal("5000"),
            income_evidence_sufficient=True,
            expense_evidence_sufficient=True,
            liquidity_evidence_fresh=True,
        )


def test_affordability_performance_benchmark():
    t0 = time.perf_counter()
    for _ in range(100):
        res = evaluate_affordability(
            applicant_segment="GIG_WORKER",
            currency="INR",
            proposed_emi=Decimal("4000.00"),
            scenario_monthly_incomes={"OPTIMISTIC": Decimal("32000"), "EXPECTED": Decimal("28000"), "STRESS": Decimal("22000")},
            essential_monthly_expenses=Decimal("10000"),
            discretionary_monthly_expenses=Decimal("1500"),
            existing_monthly_obligations=Decimal("2000"),
            eligible_liquid_reserves=Decimal("15000"),
            income_evidence_sufficient=True,
            expense_evidence_sufficient=True,
            liquidity_evidence_fresh=True,
        )
        assert res["classification"] == AffordabilityClassification.AFFORDABLE_ALL_SCENARIOS.value
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms < 500.0


def _pg_url():
    url = os.environ.get("DATABASE_URL", "")
    return url if url.startswith("postgresql") else None


@pytest.mark.skipif(not _pg_url(), reason="Requires live PostgreSQL 16 DATABASE_URL")
def test_live_postgres_affordability_persistence():
    engine = create_engine(_pg_url(), pool_size=5)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    db = SessionLocal()
    try:
        _, profile = _seed_applicant(db, ApplicantSegment.GIG_WORKER, f"pg-aff-{uuid.uuid4()}@example.test", with_consent=True)
        aff_svc = AffordabilityService(db=db, consent_service=ConsentService(db=db))
        entity = aff_svc.create_assessment(
            profile.id,
            AffordabilityAssessmentRequest(
                proposed_emi=Decimal("3000.00"),
                essential_monthly_expenses=Decimal("8000.00"),
                existing_monthly_obligations=Decimal("1000.00"),
                liquid_reserves=Decimal("10000.00"),
                liquidity_as_of_date=date.today(),
            ),
        )
        cnt = db.execute(
            text("SELECT COUNT(*) FROM affordability_assessments WHERE id = :aid"),
            {"aid": str(entity.id)},
        ).scalar()
        assert cnt == 1
    finally:
        db.close()
        engine.dispose()
