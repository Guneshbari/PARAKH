"""Idempotent, real-ML-powered full demo data seeder for CREDORA (PARAKH).

Enriches existing base accounts (admin, reviewer, arjun.verma, student.demo) and
creates 16 additional historical demo applicants (10 gig workers + 6 students).

Every gig worker receives:
  - Granted Consent records (PLATFORM, FINANCIAL_ACTIVITY, UTILITY)
  - 90-day FinancialSignal with telemetry_series (13 weekly payouts + 90 daily shifts)
  - Real ML credit assessment via AssessmentService + VolatilityAwareRiskModel + TreeSHAP

Every student receives:
  - Granted Consent records
  - Realistic, varied StudentFundingRecord, StudentExpenseRecord, StudentLiquidityRecord
  - Real credit assessment via AssessmentService (deterministic student engine)

All profiles share interrelated:
  - Applications, CreditAssessments, ReviewOutcomes (by reviewer@parakh.internal), AuditLogs
  - DocumentRequests & OperationalAlerts
  - FlexiCredit IncomeSources & 90-day IncomeEvents for key gig workers

Safety:
  - Idempotent: safe to run multiple times without creating duplicates.
  - In production (APP_ENV=production), requires --confirm-production-seed.
"""
from __future__ import annotations

import argparse
import hashlib
import math
import os
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
for _p in (SCRIPT_DIR, ROOT, BACKEND, BACKEND / "scripts"):
    if _p.exists() and str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assessment.factory import create_assessment_engine
from app.core.config import settings
from app.core.database import SessionLocal
from app.core.security import hash_password
from app.models.applicant import ApplicantProfile, ApplicantSegment
from app.models.application import Application, ApplicationStatus
from app.models.assessment import CreditAssessment, RiskLevel
from app.models.audit import AuditLog
from app.models.consent import Consent, ConsentDataSource
from app.models.document_request import AllowedFileType, DocumentRequest, DocumentRequestStatus, DocumentType
from app.models.financial_signal import FinancialSignal, SignalSource
from app.models.income import (
    EvidenceProvenance as IncomeProvenance,
    IncomeEvent,
    IncomeEventStatus,
    IncomeEventType,
    IncomeSource,
    IncomeSourceCategory,
    IncomeSourceStatus,
    VerificationStatus as IncomeVerificationStatus,
)
from app.models.model_version import ModelVersion
from app.models.operational_alert import (
    OperationalAlert,
    OperationalAlertSeverity,
    OperationalAlertStatus,
    OperationalAlertType,
)
from app.models.review import ReviewOutcome, ReviewOutcomeType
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
from app.services.assessment import AssessmentService
from seed_demo_data import DEMO_APPLICANTS

NOW = datetime.now(timezone.utc)
DEMO_PASSWORD = os.environ.get("DEMO_PASSWORD", "Password123!")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "AdminPassword123!")
REVIEWER_EMAIL = "reviewer@parakh.internal"
ADMIN_EMAIL = "admin@parakh.com"
ARJUN_EMAIL = "arjun.verma@example.com"
STUDENT_DEMO_EMAIL = "student.demo@credora.example"


def _build_gig_telemetry(
    *,
    anchor_dt: datetime,
    base_weekly: float,
    volatility_pct: float,
    trend_per_week: float,
    active_ratio: float,
    seed_key: str,
) -> dict:
    """Build deterministic, realistic 90-day gig telemetry (chronological oldest -> newest)."""
    h = int(hashlib.sha256(seed_key.encode()).hexdigest()[:8], 16)
    base_date = (anchor_dt - timedelta(days=1)).date()

    payouts = []
    # Chronological: oldest (12 weeks ago) to newest (base_date)
    for idx in range(13):
        weeks_ago = 12 - idx
        p_date = base_date - timedelta(days=weeks_ago * 7)
        wave = math.sin((idx + (h % 7)) * 0.9) * volatility_pct
        amount = max(1200.0, round(base_weekly + trend_per_week * idx + base_weekly * wave, 2))
        payouts.append(
            {
                "payout_timestamp": f"{p_date.isoformat()}T12:00:00Z",
                "net_amount": amount,
                "gross_amount": round(amount * 1.15, 2),
                "active_days": max(2, min(7, int(round(active_ratio * 7)))),
                "cycle_index": idx + 1,
            }
        )

    daily_activity = []
    daily_base = base_weekly / max(3.0, active_ratio * 7.0)
    # Realistic mid-window income shock dip + recovery arc (Days 32..53)
    # Lower-volatility workers rebound quickly; high-volatility workers recover slowly.
    shock_start = 32
    shock_depth = min(0.75, 0.25 + volatility_pct * 0.75)
    recovery_rate = max(0.025, 0.095 - volatility_pct * 0.12)
    for idx in range(90):
        days_ago = 89 - idx
        s_date = base_date - timedelta(days=days_ago)
        is_wknd = s_date.weekday() >= 5
        slot = (idx * 37 + h) % 100
        is_active = slot < int(active_ratio * 100)
        shock_mult = 1.0
        if shock_start <= idx <= shock_start + 21:
            off = idx - shock_start
            if off < 3:
                shock_mult = max(0.18, 1.0 - shock_depth)
                is_active = True
            else:
                shock_mult = min(1.04, (1.0 - shock_depth) + (off - 2) * recovery_rate)
                is_active = True
        net = round(daily_base * (0.85 if is_wknd else 1.05) * shock_mult, 2) if is_active else 0.0
        gross = round(net * 1.15, 2) if is_active else 0.0
        daily_activity.append(
            {
                "date": s_date.isoformat(),
                "hours_worked": (6.0 if is_wknd else 8.5) if is_active else 0.0,
                "is_active": is_active,
                "is_weekend": is_wknd,
                "net_earnings": net,
                "gross_earnings": gross,
                "platform_fee": round(gross - net, 2),
            }
        )

    return {
        "observed_days": 90,
        "weekly_payouts": payouts,
        "daily_activity": daily_activity,
        "active_signal_groups": ["GIG_PLATFORM", "CASHFLOW_BUFFER", "PAYMENT_DISCIPLINE"],
    }


def _ensure_consents(db: Session, application: Application, profile: ApplicantProfile, ts: datetime) -> None:
    for src in (ConsentDataSource.PLATFORM, ConsentDataSource.FINANCIAL_ACTIVITY, ConsentDataSource.UTILITY):
        exists = db.scalar(
            select(Consent).where(
                Consent.application_id == application.id,
                Consent.data_source == src,
            )
        )
        if not exists:
            db.add(
                Consent(
                    id=uuid.uuid4(),
                    application_id=application.id,
                    applicant_profile_id=profile.id,
                    data_source=src,
                    purpose="Alternative creditworthiness assessment",
                    granted=True,
                    granted_at=ts,
                    created_at=ts,
                    updated_at=ts,
                )
            )
    db.flush()


def _ensure_gig_signal(
    db: Session,
    application: Application,
    profile: ApplicantProfile,
    *,
    anchor_dt: datetime,
    base_weekly: float,
    volatility_pct: float,
    trend_per_week: float,
    active_ratio: float,
    buffer_amount: float,
    existing_obligation: float,
    rating: float,
    reliability: float,
    seed_key: str,
) -> FinancialSignal:
    existing = db.scalar(
        select(FinancialSignal).where(
            FinancialSignal.application_id == application.id,
            FinancialSignal.source == SignalSource.PLATFORM,
        )
    )
    if existing:
        return existing

    telemetry = _build_gig_telemetry(
        anchor_dt=anchor_dt,
        base_weekly=base_weekly,
        volatility_pct=volatility_pct,
        trend_per_week=trend_per_week,
        active_ratio=active_ratio,
        seed_key=seed_key,
    )
    amounts = [p["net_amount"] for p in telemetry["weekly_payouts"]]
    avg_wk = sum(amounts) / len(amounts)
    sorted_a = sorted(amounts)
    med_wk = sorted_a[len(sorted_a) // 2]
    monthly_avg = round(avg_wk * 4.33, 2)
    monthly_med = round(med_wk * 4.33, 2)
    active_days = sum(1 for d in telemetry["daily_activity"] if d["is_active"])
    trend = "UPWARD" if trend_per_week > 25 else ("DOWNWARD" if trend_per_week < -25 else "STABLE")

    sig = FinancialSignal(
        id=uuid.uuid4(),
        application_id=application.id,
        applicant_profile_id=profile.id,
        source=SignalSource.PLATFORM,
        measurement_period_start=(anchor_dt - timedelta(days=90)).date(),
        measurement_period_end=(anchor_dt - timedelta(days=1)).date(),
        average_income=Decimal(str(monthly_avg)),
        median_income=Decimal(str(monthly_med)),
        income_volatility=Decimal(str(round(volatility_pct, 4))),
        income_trend=trend,
        active_days=active_days,
        payment_regularity=Decimal(str(round(reliability, 4))),
        cashflow_buffer=Decimal(str(round(buffer_amount, 2))),
        existing_obligation=Decimal(str(round(existing_obligation, 2))),
        platform_rating=Decimal(str(round(rating, 2))),
        repayment_reliability=Decimal(str(round(reliability, 4))),
        telemetry_series=telemetry,
        signal_metadata={"seeded": True, "provenance": "SYNTHETIC_TEST_DATA", "seed_key": seed_key},
        created_at=anchor_dt,
    )
    db.add(sig)
    db.flush()
    return sig


def _ensure_student_financials(
    db: Session,
    student: StudentProfile,
    *,
    label: str,
    primary_funding: float,
    secondary_funding: float,
    living_expense: float,
    education_expense: float,
    savings_balance: float,
    verified: bool,
) -> None:
    if db.scalar(select(StudentFundingRecord).where(StudentFundingRecord.student_profile_id == student.id)):
        return

    status = VerificationStatus.VERIFIED if verified else VerificationStatus.PENDING_REVIEW
    prov = EvidenceProvenance.SYNTHETIC_TEST_DATA

    db.add_all(
        [
            StudentFundingRecord(
                id=uuid.uuid4(),
                student_profile_id=student.id,
                source_type=FundingSourceType.SCHOLARSHIP,
                provider_or_source=f"Merit Scholarship — {label}",
                amount=Decimal(str(primary_funding)),
                frequency=FundingFrequency.MONTHLY,
                payment_status="ACTIVE",
                payment_regularity="REGULAR",
                expected_continuity="HIGH",
                evidence_reference=f"DEMO:{label}:SCHOL-1",
                evidence_provenance=prov,
                verification_status=status,
                reviewer_notes="Seeded realistic demo funding record.",
                is_active=True,
            ),
            StudentFundingRecord(
                id=uuid.uuid4(),
                student_profile_id=student.id,
                source_type=FundingSourceType.FAMILY_SUPPORT,
                provider_or_source=f"Family Support — {label}",
                amount=Decimal(str(secondary_funding)),
                frequency=FundingFrequency.MONTHLY,
                payment_status="ACTIVE",
                payment_regularity="REGULAR",
                expected_continuity="HIGH",
                evidence_reference=f"DEMO:{label}:FAM-1",
                evidence_provenance=prov,
                verification_status=status,
                reviewer_notes="Seeded realistic demo funding record.",
                is_active=True,
            ),
            StudentExpenseRecord(
                id=uuid.uuid4(),
                student_profile_id=student.id,
                category=ExpenseCategory.LIVING,
                description="Hostel & monthly living expenses",
                amount=Decimal(str(living_expense)),
                frequency=FundingFrequency.MONTHLY,
                is_debt_obligation=False,
                evidence_reference=f"DEMO:{label}:EXP-1",
                evidence_provenance=prov,
                verification_status=status,
                reviewer_notes="Seeded realistic demo expense record.",
            ),
            StudentExpenseRecord(
                id=uuid.uuid4(),
                student_profile_id=student.id,
                category=ExpenseCategory.EDUCATION,
                description="Books, lab fees & course materials",
                amount=Decimal(str(education_expense)),
                frequency=FundingFrequency.MONTHLY,
                is_debt_obligation=False,
                evidence_reference=f"DEMO:{label}:EXP-2",
                evidence_provenance=prov,
                verification_status=status,
                reviewer_notes="Seeded realistic demo expense record.",
            ),
            StudentLiquidityRecord(
                id=uuid.uuid4(),
                student_profile_id=student.id,
                reserve_type=LiquidityType.SAVINGS,
                description="Emergency savings reserve",
                balance=Decimal(str(savings_balance)),
                as_of_date=NOW.date(),
                evidence_reference=f"DEMO:{label}:LIQ-1",
                evidence_provenance=prov,
                verification_status=status,
                reviewer_notes="Seeded realistic demo liquidity reserve.",
            ),
        ]
    )
    db.flush()


def _ensure_flexicredit_income_sources(
    db: Session,
    profile: ApplicantProfile,
    application: Application,
    sources_spec: list[tuple[str, str, IncomeSourceCategory, float, float]],
) -> None:
    """Seed realistic multi-source FlexiCredit IncomeSources + 12 weeks of IncomeEvents."""
    for display_name, src_id, category, base_weekly, volatility_pct in sources_spec:
        src = db.scalar(
            select(IncomeSource).where(
                IncomeSource.applicant_profile_id == profile.id,
                IncomeSource.source_identifier == src_id,
            )
        )
        if not src:
            src = IncomeSource(
                id=uuid.uuid4(),
                applicant_profile_id=profile.id,
                application_id=application.id,
                display_name=display_name,
                source_identifier=src_id,
                category=category,
                currency="INR",
                status=IncomeSourceStatus.ACTIVE,
                provenance=IncomeProvenance.SYNTHETIC_TEST_DATA,
                verification_status=IncomeVerificationStatus.VERIFIED,
                expected_cadence_days=7,
                evidence_reference=f"DEMO:FLEXI:{src_id}",
                observation_metadata={"seeded": True},
            )
            db.add(src)
            db.flush()

        existing_evt = db.scalar(
            select(IncomeEvent).where(IncomeEvent.income_source_id == src.id)
        )
        if existing_evt:
            continue

        base_date = NOW.date() - timedelta(days=1)
        for idx in range(12):
            weeks_ago = 11 - idx
            p_date = base_date - timedelta(days=weeks_ago * 7)
            occurred = datetime(p_date.year, p_date.month, p_date.day, 12, 0, tzinfo=timezone.utc)
            settled = occurred + timedelta(hours=6)
            amount = round(base_weekly * (1.0 + math.sin(idx * 1.1) * volatility_pct), 2)
            ext_id = f"{src_id}-wk-{idx+1:02d}"
            idem = hashlib.sha256(f"{src.id}:{ext_id}".encode()).hexdigest()
            db.add(
                IncomeEvent(
                    id=uuid.uuid4(),
                    income_source_id=src.id,
                    applicant_profile_id=profile.id,
                    external_event_id=ext_id,
                    idempotency_key=idem,
                    event_type=IncomeEventType.PAYOUT,
                    status=IncomeEventStatus.SETTLED,
                    gross_amount=Decimal(str(amount)),
                    currency="INR",
                    normalized_amount=Decimal(str(amount)),
                    normalized_currency="INR",
                    conversion_rate=Decimal("1.000000"),
                    normalization_method="IDENTITY",
                    earning_period_start=p_date - timedelta(days=6),
                    earning_period_end=p_date,
                    occurred_at_utc=occurred,
                    settled_at_utc=settled,
                    original_timezone_offset="+05:30",
                    provenance=IncomeProvenance.SYNTHETIC_TEST_DATA,
                    verification_status=IncomeVerificationStatus.VERIFIED,
                    event_metadata={"seeded": True},
                )
            )
    db.flush()


def _gig_params_for(item: dict) -> dict:
    """Derive realistic telemetry parameters calibrated against the frozen LightGBM model."""
    risk = item["risk"]
    if risk == RiskLevel.LOWER:
        return {
            "base_weekly": 9000.0,
            "volatility_pct": 0.12,
            "trend_per_week": 100.0,
            "active_ratio": 0.88,
            "buffer_amount": 35000.0,
            "existing_obligation": 1500.0,
            "rating": 4.88,
            "reliability": 0.96,
        }
    if risk == RiskLevel.MODERATE:
        return {
            "base_weekly": 3800.0,
            "volatility_pct": 0.38,
            "trend_per_week": -140.0,
            "active_ratio": 0.58,
            "buffer_amount": 2000.0,
            "existing_obligation": 6800.0,
            "rating": 4.15,
            "reliability": 0.68,
        }
    # HIGHER risk
    return {
        "base_weekly": 2200.0,
        "volatility_pct": 0.58,
        "trend_per_week": -180.0,
        "active_ratio": 0.40,
        "buffer_amount": 200.0,
        "existing_obligation": 10500.0,
        "rating": 3.55,
        "reliability": 0.44,
    }


def _student_params_for(item: dict, idx: int) -> dict:
    if item["risk"] == RiskLevel.LOWER:
        return {
            "primary_funding": 15000.0 + idx * 500.0,
            "secondary_funding": 9000.0,
            "living_expense": 8500.0,
            "education_expense": 3200.0,
            "savings_balance": 35000.0,
            "verified": True,
        }
    return {
        "primary_funding": 9500.0,
        "secondary_funding": 5500.0,
        "living_expense": 9200.0,
        "education_expense": 4500.0,
        "savings_balance": 14000.0,
        "verified": item["status"] != ApplicationStatus.MANUAL_REVIEW,
    }


def seed_all() -> None:
    db = SessionLocal()
    ml_engine = create_assessment_engine("ml", attach_model=True)
    assessment_svc = AssessmentService(db)
    pw_hash = hash_password(DEMO_PASSWORD)

    try:
        reviewer = db.scalar(select(User).where(User.email == REVIEWER_EMAIL))
        if not reviewer:
            reviewer = User(
                id=uuid.uuid4(),
                email=REVIEWER_EMAIL,
                password_hash=pw_hash,
                role=UserRole.REVIEWER,
                is_active=True,
            )
            db.add(reviewer)
            db.flush()

        admin_user = db.scalar(select(User).where(User.email == ADMIN_EMAIL))
        if not admin_user:
            admin_user = User(
                id=uuid.uuid4(),
                email=ADMIN_EMAIL,
                password_hash=hash_password(ADMIN_PASSWORD),
                role=UserRole.ADMIN,
                is_active=True,
            )
            db.add(admin_user)
            db.flush()

        model_version = db.scalar(select(ModelVersion).where(ModelVersion.is_active.is_(True)))
        if not model_version:
            model_version = ModelVersion(
                id=uuid.uuid4(),
                model_name="volatility-aware-risk-model",
                version="1.0.0",
                algorithm="lightgbm-volatility-aware",
                description="Frozen Volatility-Aware LightGBM model with TreeSHAP explainability",
                is_active=True,
            )
            db.add(model_version)
            db.flush()

        seeded_apps = 0
        assessed_apps = 0
        failed_assessments: list[str] = []

        # 1) Create/enrich primary frontend demo applicant: arjun.verma@example.com
        arjun_user = db.scalar(select(User).where(User.email == ARJUN_EMAIL))
        if not arjun_user:
            arjun_user = User(
                id=uuid.uuid4(),
                email=ARJUN_EMAIL,
                password_hash=pw_hash,
                role=UserRole.APPLICANT,
                is_active=True,
            )
            db.add(arjun_user)
            db.flush()
        if arjun_user:
            arjun_profile = db.scalar(select(ApplicantProfile).where(ApplicantProfile.user_id == arjun_user.id))
            if not arjun_profile:
                arjun_profile = ApplicantProfile(
                    id=uuid.uuid4(),
                    user_id=arjun_user.id,
                    applicant_segment=ApplicantSegment.GIG_WORKER,
                    gig_work_type="Swiggy & Zomato Delivery Partner",
                    years_working=Decimal("2.4"),
                    average_working_days=25,
                    business_or_loan_purpose="Two-Wheeler EV Battery Upgrade & Gear",
                )
                db.add(arjun_profile)
                db.flush()

            arjun_app = db.scalar(select(Application).where(Application.applicant_profile_id == arjun_profile.id))
            if not arjun_app:
                arjun_ts = NOW - timedelta(days=14)
                arjun_app = Application(
                    id=uuid.uuid4(),
                    applicant_profile_id=arjun_profile.id,
                    requested_loan_amount=Decimal("45000.00"),
                    loan_purpose="Two-Wheeler EV Battery Upgrade & Gear",
                    preferred_repayment_period=18,
                    status=ApplicationStatus.SUBMITTED,
                    created_at=arjun_ts,
                    updated_at=arjun_ts,
                )
                db.add(arjun_app)
                db.flush()
                seeded_apps += 1
            else:
                arjun_ts = arjun_app.created_at or (NOW - timedelta(days=14))

            _ensure_consents(db, arjun_app, arjun_profile, arjun_ts)
            _ensure_gig_signal(
                db,
                arjun_app,
                arjun_profile,
                anchor_dt=arjun_ts,
                base_weekly=8200.0,
                volatility_pct=0.16,
                trend_per_week=85.0,
                active_ratio=0.84,
                buffer_amount=26500.0,
                existing_obligation=3200.0,
                rating=4.78,
                reliability=0.92,
                seed_key=ARJUN_EMAIL,
            )
            _ensure_flexicredit_income_sources(
                db,
                arjun_profile,
                arjun_app,
                [
                    ("Swiggy Delivery", "swiggy-arjun", IncomeSourceCategory.DELIVERY_PLATFORM, 5100.0, 0.14),
                    ("Zomato Delivery", "zomato-arjun", IncomeSourceCategory.DELIVERY_PLATFORM, 3100.0, 0.18),
                ],
            )
            if not db.scalar(select(CreditAssessment).where(CreditAssessment.application_id == arjun_app.id)):
                try:
                    assessment = assessment_svc.assess_application(
                        arjun_app.id,
                        model_version_id=model_version.id,
                        engine=ml_engine,
                        enforce_consent=True,
                        auto_commit=False,
                    )
                    arjun_app.status = ApplicationStatus.ASSESSED
                    assessed_apps += 1
                    print(f"[ML] {ARJUN_EMAIL}: score={assessment.credit_score} risk={assessment.risk_level.value} prob={assessment.risk_probability}")
                except Exception as exc:
                    failed_assessments.append(f"{ARJUN_EMAIL}: {exc}")

        # 2) Create/enrich primary frontend demo student: student.demo@credora.example
        stu_user = db.scalar(select(User).where(User.email == STUDENT_DEMO_EMAIL))
        if not stu_user:
            stu_user = User(
                id=uuid.uuid4(),
                email=STUDENT_DEMO_EMAIL,
                password_hash=pw_hash,
                role=UserRole.APPLICANT,
                is_active=True,
            )
            db.add(stu_user)
            db.flush()
        if stu_user:
            stu_profile = db.scalar(select(ApplicantProfile).where(ApplicantProfile.user_id == stu_user.id))
            if not stu_profile:
                stu_profile = ApplicantProfile(
                    id=uuid.uuid4(),
                    user_id=stu_user.id,
                    applicant_segment=ApplicantSegment.STUDENT,
                    business_or_loan_purpose="Semester Tuition & Research Hardware",
                )
                db.add(stu_profile)
                db.flush()
            stu_rec = db.scalar(select(StudentProfile).where(StudentProfile.applicant_profile_id == stu_profile.id))
            if not stu_rec:
                stu_rec = StudentProfile(
                    id=uuid.uuid4(),
                    applicant_profile_id=stu_profile.id,
                    institution_name="National Institute of Technology",
                    institution_type="UNIVERSITY",
                    course_or_programme="Computer Science & Engineering",
                    degree="B.Tech",
                    academic_year=3,
                    semester=6,
                    enrolment_status="ENROLLED",
                    expected_graduation_date=date(2027, 6, 30),
                    city="Pune",
                    expected_repayment_source="Summer internship stipend & merit scholarship",
                )
                db.add(stu_rec)
                db.flush()
            _ensure_student_financials(
                db,
                stu_rec,
                label="student-demo",
                primary_funding=12000.0,
                secondary_funding=6500.0,
                living_expense=8500.0,
                education_expense=3000.0,
                savings_balance=28000.0,
                verified=True,
            )
            if stu_profile:
                stu_app = db.scalar(select(Application).where(Application.applicant_profile_id == stu_profile.id))
                if not stu_app:
                    stu_ts = NOW - timedelta(days=10)
                    stu_app = Application(
                        id=uuid.uuid4(),
                        applicant_profile_id=stu_profile.id,
                        requested_loan_amount=Decimal("40000.00"),
                        loan_purpose="Semester Tuition & Research Hardware",
                        preferred_repayment_period=18,
                        status=ApplicationStatus.SUBMITTED,
                        created_at=stu_ts,
                        updated_at=stu_ts,
                    )
                    db.add(stu_app)
                    db.flush()
                    seeded_apps += 1
                else:
                    stu_ts = stu_app.created_at or (NOW - timedelta(days=10))

                _ensure_consents(db, stu_app, stu_profile, stu_ts)
                if not db.scalar(select(CreditAssessment).where(CreditAssessment.application_id == stu_app.id)):
                    try:
                        assessment = assessment_svc.assess_application(
                            stu_app.id,
                            model_version_id=model_version.id,
                            engine=ml_engine,
                            enforce_consent=True,
                            auto_commit=False,
                        )
                        stu_app.status = ApplicationStatus.ASSESSED
                        assessed_apps += 1
                        print(f"[STU] {STUDENT_DEMO_EMAIL}: score={assessment.credit_score} risk={assessment.risk_level.value} prob={assessment.risk_probability}")
                    except Exception as exc:
                        failed_assessments.append(f"{STUDENT_DEMO_EMAIL}: {exc}")

        # 3) Seed all 16 historical applicants (10 gig workers + 6 students) with real ML/student assessments
        for idx, item in enumerate(DEMO_APPLICANTS):
            email = item["email"]
            ts = NOW - timedelta(days=item["days_ago"])
            reviewed_ts = ts + timedelta(days=1, hours=2)

            user = db.scalar(select(User).where(User.email == email))
            if not user:
                user = User(
                    id=uuid.uuid4(),
                    email=email,
                    password_hash=pw_hash,
                    role=UserRole.APPLICANT,
                    is_active=True,
                    created_at=ts,
                    updated_at=ts,
                )
                db.add(user)
                db.flush()

            profile = db.scalar(select(ApplicantProfile).where(ApplicantProfile.user_id == user.id))
            if not profile:
                profile = ApplicantProfile(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    applicant_segment=item["segment"],
                    gig_work_type=item.get("gig_work_type"),
                    years_working=item.get("years_working"),
                    average_working_days=item.get("avg_days"),
                    business_or_loan_purpose=item["purpose"],
                    created_at=ts,
                    updated_at=ts,
                )
                db.add(profile)
                db.flush()

            if item["segment"] == ApplicantSegment.STUDENT:
                student = db.scalar(select(StudentProfile).where(StudentProfile.applicant_profile_id == profile.id))
                if not student:
                    student = StudentProfile(
                        id=uuid.uuid4(),
                        applicant_profile_id=profile.id,
                        institution_name=item["institution"],
                        institution_type="UNIVERSITY",
                        course_or_programme=item["course"],
                        degree=item["degree"],
                        academic_year=item["year"],
                        semester=item["semester"],
                        enrolment_status="ENROLLED",
                        expected_graduation_date=date(2027, 6, 30),
                        city=item["city"],
                        expected_repayment_source=item["repayment_source"],
                        created_at=ts,
                        updated_at=ts,
                    )
                    db.add(student)
                    db.flush()
                _ensure_student_financials(
                    db,
                    student,
                    label=email.split("@")[0],
                    **_student_params_for(item, idx),
                )

            app_rec = db.scalar(select(Application).where(Application.applicant_profile_id == profile.id))
            if not app_rec:
                app_rec = Application(
                    id=uuid.uuid4(),
                    applicant_profile_id=profile.id,
                    requested_loan_amount=item["amount"],
                    loan_purpose=item["purpose"],
                    preferred_repayment_period=item["tenure"],
                    status=ApplicationStatus.SUBMITTED,
                    created_at=ts,
                    updated_at=ts,
                )
                db.add(app_rec)
                db.flush()
                seeded_apps += 1

            _ensure_consents(db, app_rec, profile, ts)

            if item["segment"] == ApplicantSegment.GIG_WORKER:
                gparams = _gig_params_for(item)
                _ensure_gig_signal(
                    db,
                    app_rec,
                    profile,
                    anchor_dt=ts,
                    seed_key=email,
                    **gparams,
                )
                # Seed FlexiCredit multi-source history for first 3 gig workers
                if idx < 3:
                    slug = email.split("@")[0].replace(".", "-")
                    _ensure_flexicredit_income_sources(
                        db,
                        profile,
                        app_rec,
                        [
                            (f"Primary Platform ({slug})", f"primary-{slug}", IncomeSourceCategory.DELIVERY_PLATFORM, gparams["base_weekly"] * 0.65, gparams["volatility_pct"]),
                            (f"Secondary Platform ({slug})", f"secondary-{slug}", IncomeSourceCategory.RIDE_HAILING, gparams["base_weekly"] * 0.35, gparams["volatility_pct"] * 1.15),
                        ],
                    )

            assessment = db.scalar(select(CreditAssessment).where(CreditAssessment.application_id == app_rec.id))
            if not assessment:
                try:
                    assessment = assessment_svc.assess_application(
                        app_rec.id,
                        model_version_id=model_version.id,
                        engine=ml_engine,
                        enforce_consent=True,
                        auto_commit=False,
                    )
                    # Preserve realistic workflow status lifecycle after real assessment
                    app_rec.status = item["status"]
                    app_rec.updated_at = reviewed_ts if item["review"] else ts + timedelta(hours=3)
                    assessed_apps += 1
                    tag = "ML" if item["segment"] == ApplicantSegment.GIG_WORKER else "STU"
                    print(f"[{tag}] {email}: score={assessment.credit_score} risk={assessment.risk_level.value} prob={assessment.risk_probability}")
                except Exception as exc:
                    failed_assessments.append(f"{email}: {exc}")

            # Interrelated ReviewOutcome & AuditLog
            if item["review"] and not db.scalar(select(ReviewOutcome).where(ReviewOutcome.application_id == app_rec.id)):
                outcome_type, notes = item["review"]
                rev = ReviewOutcome(
                    id=uuid.uuid4(),
                    application_id=app_rec.id,
                    reviewer_id=reviewer.id,
                    outcome=outcome_type,
                    notes=notes,
                    created_at=reviewed_ts,
                    updated_at=reviewed_ts,
                )
                db.add(rev)
                db.flush()
                db.add(
                    AuditLog(
                        id=uuid.uuid4(),
                        user_id=reviewer.id,
                        application_id=app_rec.id,
                        action="REVIEW_OUTCOME_RECORDED",
                        entity_type="REVIEW",
                        entity_id=str(rev.id),
                        audit_metadata={"applicant_name": item["full_name"], "outcome": outcome_type.value, "seeded": True},
                        created_at=reviewed_ts,
                    )
                )

                # Seed realistic DocumentRequest for ADDITIONAL_INFORMATION_REQUIRED cases
                if outcome_type == ReviewOutcomeType.ADDITIONAL_INFORMATION_REQUIRED and not db.scalar(
                    select(DocumentRequest).where(DocumentRequest.application_id == app_rec.id)
                ):
                    db.add(
                        DocumentRequest(
                            id=uuid.uuid4(),
                            application_id=app_rec.id,
                            review_id=rev.id,
                            requested_by=reviewer.id,
                            document_type=DocumentType.BANK_STATEMENT if item["segment"] == ApplicantSegment.GIG_WORKER else DocumentType.INCOME_PROOF,
                            description=notes,
                            allowed_file_types=[AllowedFileType.PDF.value, AllowedFileType.XLSX.value],
                            status=DocumentRequestStatus.PENDING,
                        )
                    )

            # Seed realistic OperationalAlert for HIGHER risk / escalated cases
            if (
                assessment
                and (assessment.risk_level in (RiskLevel.HIGHER, RiskLevel.INSUFFICIENT) or item["status"] == ApplicationStatus.MANUAL_REVIEW)
                and not db.scalar(select(OperationalAlert).where(OperationalAlert.application_id == app_rec.id))
            ):
                db.add(
                    OperationalAlert(
                        id=uuid.uuid4(),
                        alert_type=OperationalAlertType.INSUFFICIENT_DATA_REVIEW,
                        severity=OperationalAlertSeverity.WARNING if assessment.risk_level == RiskLevel.MODERATE else OperationalAlertSeverity.CRITICAL,
                        title=f"Manual review flagged: {item['full_name']}",
                        message=f"Application for {item['purpose']} (score {assessment.credit_score}, risk {assessment.risk_level.value}) requires human credit officer verification.",
                        status=OperationalAlertStatus.OPEN,
                        application_id=app_rec.id,
                        assessment_id=assessment.id,
                        alert_metadata={"seeded": True, "applicant_email": email},
                        created_at=ts + timedelta(hours=4),
                    )
                )

        db.commit()
        print(
            f"\nFULL DEMO SEED COMPLETE: created_apps={seeded_apps}, "
            f"real_assessments_run={assessed_apps}, failed_assessments={len(failed_assessments)}"
        )
        if failed_assessments:
            print("Assessment warnings:")
            for msg in failed_assessments:
                print("  -", msg)
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-production-seed",
        action="store_true",
        help="Required when APP_ENV=production to allow writing demo data.",
    )
    args = parser.parse_args()

    is_prod = (
        os.environ.get("APP_ENV", "").strip().lower() == "production"
        or settings.APP_ENV.strip().lower() == "production"
    )
    if is_prod and not args.confirm_production_seed:
        raise SystemExit(
            "ABORTED: APP_ENV=production requires --confirm-production-seed to write demo data."
        )

    seed_all()


if __name__ == "__main__":
    main()
