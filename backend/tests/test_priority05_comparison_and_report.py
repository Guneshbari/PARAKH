"""Priority 5 Comparison Dashboard & Explainable Report Tests & Benchmarks (REP-BENCH-001..020)."""
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
import os
import sys
import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

REPO_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if REPO_ROOT not in sys.path:
    sys.path.insert(0, REPO_ROOT)

from app.flexicredit.affordability import AffordabilityClassification
from app.flexicredit.report_pdf import render_report_pdf
from app.flexicredit.reporting import REPORT_CONTRACT_VERSION, build_comparison_report_payload
from app.models.applicant import ApplicantProfile, ApplicantSegment
from app.models.audit import AuditLog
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
from app.services.exceptions import EntityNotFoundError
from app.services.flexicredit_report import FlexiCreditReportService
from app.services.income_aggregation import IncomeAggregationService


def _make_sqlite_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    return SessionLocal()


def _seed_applicant(db, segment: ApplicantSegment, email: str):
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
    db.add(
        Consent(
            id=uuid.uuid4(),
            applicant_profile_id=profile.id,
            data_source=ConsentDataSource.PLATFORM,
            purpose="flexicredit_report",
            granted=True,
        )
    )
    db.commit()
    return user, profile


# ---------------------------------------------------------------------------
# REP-BENCH-001 through REP-BENCH-020 (Independent Composer & PDF Checks)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "bench_id,segment,is_syn,aff_cls,proposed_emi,exp_res,str_res,currency",
    [
        ("REP-BENCH-001_stable_fixed", "GIG_WORKER", True, "AFFORDABLE_ALL_SCENARIOS", "3000.00", "12000.00", "8000.00", "INR"),
        ("REP-BENCH-002_variable_multi", "GIG_WORKER", True, "EXPECTED_AFFORDABLE_STRESS_VULNERABLE", "4500.00", "9000.00", "2000.00", "INR"),
        ("REP-BENCH-003_concentrated", "GIG_WORKER", True, "EXPECTED_AFFORDABLE_STRESS_VULNERABLE", "3500.00", "8500.00", "1500.00", "INR"),
        ("REP-BENCH-004_delayed_payouts", "GIG_WORKER", True, "EXPECTED_AFFORDABLE_STRESS_VULNERABLE", "3000.00", "7000.00", "1000.00", "INR"),
        ("REP-BENCH-005_missing_periods", "GIG_WORKER", True, "INSUFFICIENT_EVIDENCE", "3000.00", None, None, "INR"),
        ("REP-BENCH-006_negative_stress_res", "GIG_WORKER", True, "EXPECTED_AFFORDABLE_STRESS_VULNERABLE", "4000.00", "8000.00", "-1500.00", "INR"),
        ("REP-BENCH-007_positive_exp_res", "GIG_WORKER", False, "AFFORDABLE_ALL_SCENARIOS", "2500.00", "11000.00", "6500.00", "INR"),
        ("REP-BENCH-008_insufficient", "GIG_WORKER", False, "INSUFFICIENT_EVIDENCE", "2000.00", None, None, "INR"),
        ("REP-BENCH-009_student_scholarship", "STUDENT", False, "AFFORDABLE_ALL_SCENARIOS", "2000.00", "9000.00", "7000.00", "INR"),
        ("REP-BENCH-010_student_part_time", "STUDENT", False, "EXPECTED_AFFORDABLE_STRESS_VULNERABLE", "3000.00", "6000.00", "3500.00", "INR"),
        ("REP-BENCH-011_stale_liquidity", "STUDENT", False, "INSUFFICIENT_EVIDENCE", "2000.00", None, None, "INR"),
        ("REP-BENCH-012_missing_assessment", "GIG_WORKER", False, None, None, None, None, "INR"),
        ("REP-BENCH-013_zero_income", "GIG_WORKER", False, "UNAFFORDABLE_EXPECTED", "1000.00", "-5000.00", "-5000.00", "INR"),
        ("REP-BENCH-014_zero_expenses", "GIG_WORKER", True, "AFFORDABLE_ALL_SCENARIOS", "2000.00", "15000.00", "10000.00", "INR"),
        ("REP-BENCH-015_existing_obligations", "GIG_WORKER", False, "UNAFFORDABLE_EXPECTED", "3000.00", "4000.00", "1000.00", "INR"),
        ("REP-BENCH-016_liquidity_shortfall", "GIG_WORKER", False, "EXPECTED_AFFORDABLE_STRESS_VULNERABLE", "3000.00", "6000.00", "2000.00", "INR"),
        ("REP-BENCH-017_emi_below_cap", "GIG_WORKER", True, "AFFORDABLE_ALL_SCENARIOS", "2000.00", "10000.00", "7000.00", "INR"),
        ("REP-BENCH-018_emi_above_cap", "GIG_WORKER", True, "UNAFFORDABLE_EXPECTED", "15000.00", "10000.00", "5000.00", "INR"),
        ("REP-BENCH-019_missing_emi", "GIG_WORKER", False, None, None, None, None, "INR"),
        ("REP-BENCH-020_currency_usd", "GIG_WORKER", False, "AFFORDABLE_ALL_SCENARIOS", "250.50", "1200.75", "800.25", "USD"),
    ],
)
def test_rep_bench_001_to_020_comparison_and_pdf(
    bench_id: str,
    segment: str,
    is_syn: bool,
    aff_cls: str,
    proposed_emi: str,
    exp_res: str,
    str_res: str,
    currency: str,
):
    aff_dict = (
        {
            "id": str(uuid.uuid4()),
            "classification": aff_cls,
            "evidence_sufficient": aff_cls != "INSUFFICIENT_EVIDENCE",
            "policy_version": "credora-affordability-v1.0.0",
            "currency": currency,
            "proposed_emi": proposed_emi,
            "max_sustainable_emi_expected": "6000.00" if exp_res and Decimal(exp_res) > 0 else None,
            "max_sustainable_emi_stress": "4000.00" if str_res and Decimal(str_res) > 0 else None,
            "required_minimum_liquidity_reserve": "9000.00",
            "eligible_liquid_reserves": "12000.00",
            "scenario_breakdown": {
                "EXPECTED": {
                    "monthly_income": "25000.00",
                    "essential_monthly_expenses": "8000.00",
                    "discretionary_monthly_expenses": "1000.00",
                    "existing_monthly_obligations": "1000.00",
                    "effective_residual_income": exp_res,
                    "max_sustainable_emi": "6000.00",
                    "is_affordable": aff_cls in ("AFFORDABLE_ALL_SCENARIOS", "EXPECTED_AFFORDABLE_STRESS_VULNERABLE"),
                    "breach_reasons": [] if aff_cls != "UNAFFORDABLE_EXPECTED" else ["Exceeds expected capacity"],
                },
                "STRESS": {
                    "monthly_income": "18000.00",
                    "essential_monthly_expenses": "8000.00",
                    "discretionary_monthly_expenses": "1000.00",
                    "existing_monthly_obligations": "1000.00",
                    "effective_residual_income": str_res,
                    "max_sustainable_emi": "4000.00",
                    "is_affordable": aff_cls == "AFFORDABLE_ALL_SCENARIOS",
                    "breach_reasons": [] if aff_cls == "AFFORDABLE_ALL_SCENARIOS" else ["Breaches stress safeguard"],
                },
            }
            if exp_res is not None
            else {},
            "explanation": f"Benchmark {bench_id} explanation",
            "limitations": ["Deterministic capacity check only."],
            "created_at": "2026-12-31T08:00:00+00:00",
        }
        if aff_cls is not None
        else None
    )

    payload = build_comparison_report_payload(
        applicant_profile_id="prof-123",
        applicant_segment=segment,
        is_synthetic=is_syn,
        income_summary={"primary_currency": currency, "primary_summary": {"net_settled_income": "50000.00"}},
        simulation_run={"id": "sim-1", "fixed_baseline_monthly": "22000.00", "currency": currency},
        affordability_assessment=aff_dict,
    )
    assert payload["report_contract_version"] == REPORT_CONTRACT_VERSION
    assert payload["is_synthetic_demo"] is is_syn
    assert payload["fixed_vs_variable_comparison"]["affordability_classification"] == aff_cls
    assert payload["fixed_vs_variable_comparison"]["proposed_emi"] == proposed_emi
    assert payload["currency"] == currency

    pdf_bytes = render_report_pdf(payload)
    assert pdf_bytes.startswith(b"%PDF-1.4")
    assert pdf_bytes.endswith(b"%%EOF\n")
    assert len(pdf_bytes) > 500


def test_reviewer_synthetic_demo_end_to_end_and_audit_trail():
    db = _make_sqlite_session()
    svc = FlexiCreditReportService(db=db)

    # Provision synthetic multi-source Gig Worker profiles
    demos = svc.provision_synthetic_demo_profiles()
    assert len(demos) >= 2
    target_id = demos[0]["applicant_profile_id"]

    # Run P3 + P4 + P5 analysis as Reviewer
    res = svc.run_reviewer_demo_analysis(
        applicant_profile_id=target_id,
        proposed_emi=Decimal("3000.00"),
        essential_monthly_expenses=Decimal("6000.00"),
        discretionary_monthly_expenses=Decimal("1000.00"),
        existing_monthly_obligations=Decimal("500.00"),
        liquid_reserves=Decimal("10000.00"),
        liquidity_as_of_date=date.today(),
        horizon="3_MONTHS",
        granularity="MONTHLY",
        seed=42,
    )
    assert res["was_newly_generated"] is True
    aff_id = res["affordability_assessment_id"]

    # Retrieve explainable report & download PDF without mutating persisted record
    report = svc.get_report(aff_id)
    assert report["is_synthetic_demo"] is True
    assert report["source_identifiers"]["affordability_assessment_id"] == str(aff_id)

    pdf = svc.download_report_pdf(aff_id)
    assert pdf.startswith(b"%PDF-1.4")
    assert str(aff_id).encode("ascii") in pdf

    # Verify audit events recorded
    actions = {a.action for a in db.query(AuditLog).all()}
    assert "FLEXICREDIT_DEMO_PROVISIONED" in actions
    assert "FLEXICREDIT_REPORT_ACCESSED" in actions
    assert "FLEXICREDIT_REPORT_DOWNLOADED" in actions


def test_student_comparison_and_missing_report_error():
    db = _make_sqlite_session()
    _, profile = _seed_applicant(db, ApplicantSegment.STUDENT, "sturep@example.test")
    sp = StudentProfile(
        applicant_profile_id=profile.id,
        institution_name="IIT Demo",
        course_or_programme="M.Tech",
    )
    db.add(sp)
    db.flush()
    db.add(
        StudentFundingRecord(
            student_profile_id=sp.id,
            source_type=FundingSourceType.SCHOLARSHIP,
            provider_or_source="Institute Fellowship",
            amount=Decimal("18000.00"),
            frequency=FundingFrequency.MONTHLY,
            verification_status=VerificationStatus.VERIFIED,
        )
    )
    db.add(
        StudentExpenseRecord(
            student_profile_id=sp.id,
            category=ExpenseCategory.LIVING,
            description="Hostel",
            amount=Decimal("6000.00"),
            frequency=FundingFrequency.MONTHLY,
            verification_status=VerificationStatus.VERIFIED,
        )
    )
    db.add(
        StudentLiquidityRecord(
            student_profile_id=sp.id,
            reserve_type=LiquidityType.SAVINGS,
            description="Bank",
            balance=Decimal("12000.00"),
            as_of_date=date.today(),
            verification_status=VerificationStatus.VERIFIED,
        )
    )
    db.commit()

    aff_svc = AffordabilityService(db=db, consent_service=ConsentService(db=db))
    aff = aff_svc.create_assessment(profile.id, AffordabilityAssessmentRequest(proposed_emi=Decimal("2500.00")))

    rep_svc = FlexiCreditReportService(db=db)
    rep = rep_svc.get_report(aff.id)
    assert rep["applicant_segment"] == "STUDENT"
    assert rep["is_synthetic_demo"] is False
    assert rep["fixed_vs_variable_comparison"]["affordability_classification"] == AffordabilityClassification.AFFORDABLE_ALL_SCENARIOS.value

    with pytest.raises(EntityNotFoundError):
        rep_svc.get_report(uuid.uuid4())
