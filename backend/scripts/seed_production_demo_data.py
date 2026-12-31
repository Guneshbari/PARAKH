"""Explicit, transaction-safe production demo-data seeder.

Dry-run is the default. Real writes require:
  APP_ENV=production
  DATABASE_URL=<production PostgreSQL URL>
  python backend/scripts/seed_production_demo_data.py --confirm-production-demo-seed
"""
from __future__ import annotations

import argparse
import os
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(BACKEND / "scripts"))

# Importable seeding logic. Production-only authorization is enforced by main().
from app.core.config import settings  # noqa: E402

# Reuse the existing, reviewed historical dataset.
from seed_demo_data import DEMO_APPLICANTS  # noqa: E402

from sqlalchemy import create_engine, func, select  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.models.applicant import ApplicantProfile, ApplicantSegment  # noqa: E402
from app.models.application import Application, ApplicationStatus  # noqa: E402
from app.models.assessment import CreditAssessment, RiskLevel  # noqa: E402
from app.models.audit import AuditLog  # noqa: E402
from app.models.model_version import ModelVersion  # noqa: E402
from app.models.review import ReviewOutcome, ReviewOutcomeType  # noqa: E402
from app.models.student import (  # noqa: E402
    ExpenseCategory,
    EvidenceProvenance,
    FundingFrequency,
    FundingSourceType,
    LiquidityType,
    StudentExpenseRecord,
    StudentFundingRecord,
    StudentLiquidityRecord,
    StudentProfile,
    VerificationStatus,
)
from app.models.user import User, UserRole  # noqa: E402


NOW = datetime.now(timezone.utc)
DEMO_PASSWORD = "Password123!"
REVIEWER_EMAIL = "reviewer@parakh.internal"

# These addresses match the login page's demo presets.
FRONTEND_ACCOUNTS = (
    {
        "email": "arjun.verma@example.com",
        "role": UserRole.APPLICANT,
        "segment": ApplicantSegment.GIG_WORKER,
        "purpose": "Demo applicant working-capital application",
        "amount": Decimal("45000.00"),
        "tenure": 18,
    },
    {
        "email": "student.demo@credora.example",
        "role": UserRole.APPLICANT,
        "segment": ApplicantSegment.STUDENT,
        "purpose": "Demo student education expenses",
        "amount": Decimal("85000.00"),
        "tenure": 24,
    },
)

SYNTHETIC = EvidenceProvenance.SYNTHETIC_TEST_DATA
UNVERIFIED = VerificationStatus.UNVERIFIED


def add_audit(db, *, user_id, application_id, action, entity_type,
              entity_id, metadata, timestamp):
    db.add(AuditLog(
        id=uuid.uuid4(),
        user_id=user_id,
        application_id=application_id,
        action=action,
        entity_type=entity_type,
        entity_id=str(entity_id) if entity_id else None,
        audit_metadata={
            **metadata,
            "synthetic_demo_seed": True,
            "provenance": "SYNTHETIC_TEST_DATA",
        },
        created_at=timestamp,
    ))


def add_student_financial_records(db, student_id, label):
    """Create explicitly synthetic, never-verified student financial evidence."""
    db.add_all([
        StudentFundingRecord(
            id=uuid.uuid4(),
            student_profile_id=student_id,
            source_type=FundingSourceType.FAMILY_SUPPORT,
            provider_or_source=f"Simulated family support — {label}",
            amount=Decimal("12000.00"),
            frequency=FundingFrequency.MONTHLY,
            payment_status="SIMULATED",
            payment_regularity="SIMULATED",
            expected_continuity="SIMULATED",
            evidence_reference=f"SYNTHETIC-DEMO:{label}:FUNDING-1",
            evidence_provenance=SYNTHETIC,
            verification_status=UNVERIFIED,
            reviewer_notes="Synthetic demonstration record. Not real evidence.",
            is_active=True,
        ),
        StudentFundingRecord(
            id=uuid.uuid4(),
            student_profile_id=student_id,
            source_type=FundingSourceType.PART_TIME_INCOME,
            provider_or_source=f"Simulated part-time income — {label}",
            amount=Decimal("6500.00"),
            frequency=FundingFrequency.MONTHLY,
            payment_status="SIMULATED",
            payment_regularity="SIMULATED",
            expected_continuity="SIMULATED",
            evidence_reference=f"SYNTHETIC-DEMO:{label}:FUNDING-2",
            evidence_provenance=SYNTHETIC,
            verification_status=UNVERIFIED,
            reviewer_notes="Synthetic demonstration record. Not real evidence.",
            is_active=True,
        ),
        StudentExpenseRecord(
            id=uuid.uuid4(),
            student_profile_id=student_id,
            category=ExpenseCategory.LIVING,
            description="Simulated monthly living expenses",
            amount=Decimal("9000.00"),
            frequency=FundingFrequency.MONTHLY,
            is_debt_obligation=False,
            evidence_reference=f"SYNTHETIC-DEMO:{label}:EXPENSE-1",
            evidence_provenance=SYNTHETIC,
            verification_status=UNVERIFIED,
            reviewer_notes="Synthetic demonstration record. Not real evidence.",
        ),
        StudentExpenseRecord(
            id=uuid.uuid4(),
            student_profile_id=student_id,
            category=ExpenseCategory.EDUCATION,
            description="Simulated monthly education expenses",
            amount=Decimal("4500.00"),
            frequency=FundingFrequency.MONTHLY,
            is_debt_obligation=False,
            evidence_reference=f"SYNTHETIC-DEMO:{label}:EXPENSE-2",
            evidence_provenance=SYNTHETIC,
            verification_status=UNVERIFIED,
            reviewer_notes="Synthetic demonstration record. Not real evidence.",
        ),
        StudentLiquidityRecord(
            id=uuid.uuid4(),
            student_profile_id=student_id,
            reserve_type=LiquidityType.SAVINGS,
            description="Simulated student savings reserve",
            balance=Decimal("18000.00"),
            as_of_date=NOW.date(),
            evidence_reference=f"SYNTHETIC-DEMO:{label}:LIQUIDITY-1",
            evidence_provenance=SYNTHETIC,
            verification_status=UNVERIFIED,
            reviewer_notes="Synthetic demonstration record. Not real evidence.",
        ),
    ])


def add_application(db, *, user, profile, model_version, purpose, amount,
                    tenure, timestamp, score, risk, segment, reviewer=None,
                    review_data=None, status=None, assessment_metrics=None,
                    applicant_name=None):
    assessed_at = timestamp + timedelta(hours=3)
    reviewed_at = timestamp + timedelta(days=1, hours=2) if review_data else None

    metrics = assessment_metrics or {
        "prob": Decimal("0.2400"),
        "confidence": Decimal("0.8200"),
        "dti": Decimal("0.2800"),
        "util": Decimal("0.3000"),
        "stability": Decimal("0.7800"),
        "reliability": Decimal("0.8500"),
    }

    app_status = (
        ApplicationStatus.MANUAL_REVIEW
        if review_data and review_data[0] == ReviewOutcomeType.ESCALATED
        else ApplicationStatus.ASSESSED
    )

    application = Application(
        id=uuid.uuid4(),
        applicant_profile_id=profile.id,
        requested_loan_amount=amount,
        loan_purpose=purpose,
        preferred_repayment_period=tenure,
        status=status or app_status,
        created_at=timestamp,
        updated_at=reviewed_at or assessed_at,
    )
    db.add(application)
    db.flush()

    assessment = CreditAssessment(
        id=uuid.uuid4(),
        application_id=application.id,
        model_version_id=model_version.id,
        credit_score=score,
        risk_probability=metrics["prob"],
        risk_level=risk,
        confidence=metrics["confidence"],
        debt_to_income=metrics["dti"],
        utilization=metrics["util"],
        income_stability=metrics["stability"],
        repayment_reliability=metrics["reliability"],
        assessment_status="COMPLETED",
        assessed_at=assessed_at,
        explanation=(
            {
                "synthetic_demo_seed": True,
                "provenance": "SYNTHETIC_TEST_DATA",
                "summary": "Synthetic demonstration assessment; not a real credit decision.",
                "segment": segment.value,
            }
            if applicant_name is None
            else {
                "synthetic_demo_seed": True,
                "provenance": "SYNTHETIC_TEST_DATA",
                "segment": segment.value,
                "policy_version": (
                    "credora-student-deterministic v1.2.0"
                    if segment == ApplicantSegment.STUDENT
                    else "volatility-aware-lightgbm v1.0.0"
                ),
                "summary": (
                    f"Historical demo assessment for {applicant_name} "
                    f"({segment.value}) with score {score} and risk tier {risk.value}."
                ),
                "top_factors": [
                    {
                        "feature": "income_stability",
                        "impact": round(float(metrics["stability"]) - 0.5, 3),
                    },
                    {
                        "feature": "debt_to_income",
                        "impact": round(0.35 - float(metrics["dti"]), 3),
                    },
                    {
                        "feature": "repayment_reliability",
                        "impact": round(float(metrics["reliability"]) - 0.6, 3),
                    },
                ],
            }
        ),
    )
    db.add(assessment)
    db.flush()

    add_audit(
        db,
        user_id=user.id,
        application_id=application.id,
        action="APPLICATION_SUBMITTED",
        entity_type="APPLICATION",
        entity_id=application.id,
        metadata={"synthetic_demo_seed": True},
        timestamp=timestamp,
    )
    add_audit(
        db,
        user_id=user.id,
        application_id=application.id,
        action="ASSESSMENT_COMPLETED",
        entity_type="ASSESSMENT",
        entity_id=assessment.id,
        metadata={"credit_score": score, "risk_level": risk.value},
        timestamp=assessed_at,
    )

    if review_data:
        outcome_type, notes = review_data
        review_time = reviewed_at
        review = ReviewOutcome(
            id=uuid.uuid4(),
            application_id=application.id,
            reviewer_id=reviewer.id,
            outcome=outcome_type,
            notes=f"SYNTHETIC DEMO — {notes}",
            created_at=review_time,
            updated_at=review_time,
        )
        db.add(review)
        db.flush()
        add_audit(
            db,
            user_id=reviewer.id,
            application_id=application.id,
            action="REVIEW_OUTCOME_RECORDED",
            entity_type="REVIEW",
            entity_id=review.id,
            metadata={"outcome": outcome_type.value},
            timestamp=review_time,
        )

    return application


def _run_seed_with_engine(dry_run: bool, engine):
    target_emails = [
        REVIEWER_EMAIL,
        *(account["email"] for account in FRONTEND_ACCOUNTS),
        *(item["email"] for item in DEMO_APPLICANTS),
    ]
    if len(target_emails) != len(set(email.lower() for email in target_emails)):
        raise RuntimeError("Duplicate target email detected in seed dataset.")

    session_factory = sessionmaker(
        bind=engine,
        autoflush=False,
        autocommit=False,
    )
    db = None
    try:
        db = session_factory()
        db.begin()

        normalized_target_emails = [email.lower() for email in target_emails]
        existing = db.scalars(
            select(User.email).where(
                func.lower(User.email).in_(normalized_target_emails)
            )
        ).all()
        if existing:
            raise RuntimeError(
                "Target demo account(s) already exist; refusing partial or duplicate "
                f"seed. Conflicting email(s): {', '.join(sorted(existing))}"
            )

        active_models = db.scalars(
            select(ModelVersion).where(ModelVersion.is_active.is_(True))
        ).all()
        if len(active_models) != 1:
            raise RuntimeError(
                "Expected exactly one active model version; "
                f"found {len(active_models)}. No fallback model will be used."
            )
        model_version = active_models[0]

        reviewer = User(
            id=uuid.uuid4(),
            email=REVIEWER_EMAIL,
            password_hash=hash_password(DEMO_PASSWORD),
            role=UserRole.REVIEWER,
            is_active=True,
            created_at=NOW,
            updated_at=NOW,
        )
        db.add(reviewer)
        db.flush()

        # Create the two frontend applicant accounts and their initial records.
        for account in FRONTEND_ACCOUNTS:
            user = User(
                id=uuid.uuid4(),
                email=account["email"],
                password_hash=hash_password(DEMO_PASSWORD),
                role=account["role"],
                is_active=True,
                created_at=NOW,
                updated_at=NOW,
            )
            db.add(user)
            db.flush()

            profile = ApplicantProfile(
                id=uuid.uuid4(),
                user_id=user.id,
                applicant_segment=account["segment"],
                business_or_loan_purpose=account["purpose"],
                created_at=NOW,
                updated_at=NOW,
            )
            db.add(profile)
            db.flush()

            if account["segment"] == ApplicantSegment.STUDENT:
                student = StudentProfile(
                    id=uuid.uuid4(),
                    applicant_profile_id=profile.id,
                    institution_name="Synthetic Demo University",
                    institution_type="UNIVERSITY",
                    course_or_programme="Computer Science",
                    degree="B.Tech",
                    academic_year=3,
                    semester=6,
                    enrolment_status="ENROLLED",
                    expected_graduation_date=date(2027, 6, 30),
                    city="Mumbai",
                    expected_repayment_source="Simulated employment income",
                    created_at=NOW,
                    updated_at=NOW,
                )
                db.add(student)
                db.flush()
                add_student_financial_records(db, student.id, "student-demo")

            add_application(
                db,
                user=user,
                profile=profile,
                model_version=model_version,
                purpose=account["purpose"],
                amount=account["amount"],
                tenure=account["tenure"],
                timestamp=NOW,
                score=710 if account["segment"] == ApplicantSegment.STUDENT else 735,
                risk=RiskLevel.MODERATE,
                segment=account["segment"],
            )

        # Recreate the existing 16 historical applicants and their assessments.
        for item in DEMO_APPLICANTS:
            created_at = NOW - timedelta(days=item["days_ago"])
            user = User(
                id=uuid.uuid4(),
                email=item["email"],
                password_hash=hash_password(DEMO_PASSWORD),
                role=UserRole.APPLICANT,
                is_active=True,
                created_at=created_at,
                updated_at=created_at,
            )
            db.add(user)
            db.flush()

            profile = ApplicantProfile(
                id=uuid.uuid4(),
                user_id=user.id,
                applicant_segment=item["segment"],
                gig_work_type=item.get("gig_work_type"),
                years_working=item.get("years_working"),
                average_working_days=item.get("avg_days"),
                business_or_loan_purpose=item["purpose"],
                created_at=created_at,
                updated_at=created_at,
            )
            db.add(profile)
            db.flush()

            if item["segment"] == ApplicantSegment.STUDENT:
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
                    created_at=created_at,
                    updated_at=created_at,
                )
                db.add(student)
                db.flush()
                add_student_financial_records(
                    db, student.id, item["email"].split("@")[0]
                )

            add_application(
                db,
                user=user,
                profile=profile,
                model_version=model_version,
                purpose=item["purpose"],
                amount=item["amount"],
                tenure=item["tenure"],
                timestamp=created_at,
                score=item["score"],
                risk=item["risk"],
                segment=item["segment"],
                reviewer=reviewer,
                review_data=item["review"],
                status=item["status"],
                assessment_metrics={
                    "prob": item["prob"],
                    "confidence": item["confidence"],
                    "dti": item["dti"],
                    "util": item["util"],
                    "stability": item["stability"],
                    "reliability": item["reliability"],
                },
                applicant_name=item["full_name"],
            )

        # Flush every insert and constraint before reporting a successful dry-run.
        db.flush()

        summary = (
            f"reviewer=1, frontend_accounts={len(FRONTEND_ACCOUNTS)}, "
            f"historical_applicants={len(DEMO_APPLICANTS)}, "
            f"student_financial_records={sum(5 for x in DEMO_APPLICANTS if x['segment'] == ApplicantSegment.STUDENT) + 5}"
        )
        if dry_run:
            db.rollback()
            print(f"DRY-RUN PASSED; transaction rolled back. Planned: {summary}")
        else:
            db.commit()
            print(f"PRODUCTION DEMO SEED COMMITTED. Created: {summary}")

    except Exception:
        if db is not None:
            db.rollback()
        raise
    finally:
        if db is not None:
            db.close()


def run_seed(
    dry_run: bool,
    confirm_production_write: bool = False,
):
    """Production-only entry point; writes require explicit authorization."""
    if not dry_run:
        if not confirm_production_write:
            raise RuntimeError(
                "Production writes require explicit confirmation."
            )
        if os.environ.get("APP_ENV", "").strip().lower() != "production":
            raise RuntimeError("Production writes require APP_ENV=production.")
        if settings.APP_ENV.strip().lower() != "production":
            raise RuntimeError(
                "Production writes require application settings to identify production."
            )

    engine = create_engine(
        settings.DATABASE_URL,
        pool_pre_ping=True,
        pool_size=settings.DB_POOL_SIZE,
        max_overflow=settings.DB_MAX_OVERFLOW,
        pool_timeout=settings.DB_POOL_TIMEOUT,
        pool_recycle=settings.DB_POOL_RECYCLE,
    )
    try:
        if engine.dialect.name != "postgresql":
            raise RuntimeError(
                "Refusing to seed non-PostgreSQL database "
                f"(dialect={engine.dialect.name})."
            )
        _run_seed_with_engine(dry_run=dry_run, engine=engine)
    finally:
        engine.dispose()


def main():
    if os.environ.get("APP_ENV", "").strip().lower() != "production":
        raise SystemExit("ABORTED: APP_ENV must be explicitly set to production.")

    if not os.environ.get("DATABASE_URL"):
        raise SystemExit("ABORTED: DATABASE_URL is required.")

    if settings.APP_ENV.strip().lower() != "production":
        raise SystemExit("ABORTED: application settings do not identify production.")

    configured_url = os.environ["DATABASE_URL"].strip()
    if configured_url.startswith("postgres://"):
        configured_url = "postgresql+psycopg://" + configured_url[len("postgres://"):]
    elif configured_url.startswith("postgresql://"):
        configured_url = "postgresql+psycopg://" + configured_url[len("postgresql://"):]

    if settings.DATABASE_URL.strip() != configured_url:
        raise SystemExit(
            "ABORTED: configured DATABASE_URL does not match the application settings."
        )

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--confirm-production-demo-seed",
        action="store_true",
        help="Authorize database writes. Without this flag, the script only dry-runs.",
    )
    args = parser.parse_args()

    dry_run = not args.confirm_production_demo_seed
    if not dry_run and os.environ.get("APP_ENV", "").strip().lower() != "production":
        raise SystemExit("ABORTED: production confirmation requires APP_ENV=production.")

    run_seed(
        dry_run=dry_run,
        confirm_production_write=args.confirm_production_demo_seed,
    )


if __name__ == "__main__":
    main()
