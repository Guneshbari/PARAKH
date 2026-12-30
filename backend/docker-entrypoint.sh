#!/bin/sh
set -e

echo "Waiting for PostgreSQL database connection..."
python - << 'EOF'
import os
import sys
import time

db_url = os.environ.get("DATABASE_URL", "")
# Convert SQLAlchemy dialect format to standard PostgreSQL URI for psycopg
clean_url = db_url.replace("postgresql+psycopg://", "postgresql://")

import psycopg

max_retries = 30
for i in range(max_retries):
    try:
        with psycopg.connect(clean_url, connect_timeout=3) as conn:
            print("PostgreSQL database is ready!")
            sys.exit(0)
    except Exception as exc:
        print(f"Waiting for PostgreSQL... ({i+1}/{max_retries})")
        time.sleep(1)

print("Timed out waiting for PostgreSQL database.")
sys.exit(1)
EOF

RUN_MIGRATIONS="${RUN_MIGRATIONS_ON_STARTUP:-true}"
if [ "$RUN_MIGRATIONS" = "true" ]; then
    echo "Executing Alembic schema migrations..."
    alembic upgrade head
else
    echo "Skipping startup Alembic migrations (RUN_MIGRATIONS_ON_STARTUP=$RUN_MIGRATIONS)."
fi

echo "Verifying default active model version..."
python - << 'EOF'
import os
from app.core.database import SessionLocal
from app.models.user import User, UserRole
from app.models.model_version import ModelVersion
from app.core.security import hash_password

app_env = os.environ.get("APP_ENV", "development").lower().strip()
is_production = app_env == "production"
reset_demo_passwords = os.environ.get("RESET_DEMO_PASSWORDS", "false").lower().strip() == "true"

with SessionLocal() as db:
    if not db.query(ModelVersion).first():
        mv = ModelVersion(
            model_name="volatility-aware-risk-model",
            version="1.0.0",
            algorithm="lightgbm-volatility-aware",
            description="Frozen Volatility-Aware LightGBM model with TreeSHAP explainability",
            is_active=True,
        )
        db.add(mv)
        print("Seeded default active ModelVersion.")

    if is_production:
        db.commit()
        print("Skipping demo user seeding in production environment.")
        raise SystemExit(0)

    admin_email = "admin@parakh.com"
    if not db.query(User).filter(User.email == admin_email).first():
        admin_user = User(
            email=admin_email,
            password_hash=hash_password("AdminPassword123!"),
            role=UserRole.ADMIN,
            is_active=True,
        )
        db.add(admin_user)
        print(f"Seeded default administrator user ({admin_email}).")

    # Seed Demo Applicant: arjun.verma@example.com
    from app.models.applicant import ApplicantProfile
    from decimal import Decimal

    applicant_email = "arjun.verma@example.com"
    app_user = db.query(User).filter(User.email == applicant_email).first()
    if not app_user:
        app_user = User(
            email=applicant_email,
            password_hash=hash_password("Password123!"),
            role=UserRole.APPLICANT,
            is_active=True,
        )
        db.add(app_user)
        db.flush()
        print(f"Seeded demo applicant user ({applicant_email}).")
    else:
        if reset_demo_passwords:
            app_user.password_hash = hash_password("Password123!")
            app_user.is_active = True
            db.flush()

    if not db.query(ApplicantProfile).filter(ApplicantProfile.user_id == app_user.id).first():
        profile = ApplicantProfile(
            user_id=app_user.id,
            gig_work_type="GIG_WORKER",
            years_working=Decimal("1.5"),
            average_working_days=24,
            business_or_loan_purpose="Two-Wheeler EV Battery Upgrade & Gear",
        )
        db.add(profile)
        print(f"Seeded demo applicant profile for ({applicant_email}).")

    # Seed Demo Reviewer: reviewer@parakh.internal
    reviewer_email = "reviewer@parakh.internal"
    rev_user = db.query(User).filter(User.email == reviewer_email).first()
    if not rev_user:
        rev_user = User(
            email=reviewer_email,
            password_hash=hash_password("Password123!"),
            role=UserRole.REVIEWER,
            is_active=True,
        )
        db.add(rev_user)
        print(f"Seeded demo reviewer user ({reviewer_email}).")
    else:
        if reset_demo_passwords:
            rev_user.password_hash = hash_password("Password123!")
            rev_user.is_active = True
            rev_user.role = UserRole.REVIEWER

    # Seed Demo Student Applicant: student.demo@credora.example
    from datetime import date
    from app.models.applicant import ApplicantSegment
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

    student_email = "student.demo@credora.example"
    student_user = db.query(User).filter(User.email == student_email).first()
    if not student_user:
        student_user = User(
            email=student_email,
            password_hash=hash_password("Password123!"),
            role=UserRole.APPLICANT,
            is_active=True,
        )
        db.add(student_user)
        db.flush()
        print(f"Seeded demo student user ({student_email}).")

    student_ap = db.query(ApplicantProfile).filter(ApplicantProfile.user_id == student_user.id).first()
    if not student_ap:
        student_ap = ApplicantProfile(
            user_id=student_user.id,
            applicant_segment=ApplicantSegment.STUDENT,
            gig_work_type=None,
            business_or_loan_purpose="Laptop & Final-Year Research Project",
        )
        db.add(student_ap)
        db.flush()

    student_prof = db.query(StudentProfile).filter(StudentProfile.applicant_profile_id == student_ap.id).first()
    if not student_prof:
        student_prof = StudentProfile(
            applicant_profile_id=student_ap.id,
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
        db.add(student_prof)
        db.flush()

        db.add(StudentFundingRecord(
            student_profile_id=student_prof.id,
            source_type=FundingSourceType.SCHOLARSHIP,
            provider_or_source="Merit-cum-Means State Scholarship (Synthetic Demo)",
            amount=Decimal("24000.00"),
            frequency=FundingFrequency.SEMESTER,
            payment_status="ACTIVE",
            expected_continuity="HIGH",
            evidence_provenance=EvidenceProvenance.SYNTHETIC_TEST_DATA,
            verification_status=VerificationStatus.UNVERIFIED,
            is_active=True,
        ))
        db.add(StudentFundingRecord(
            student_profile_id=student_prof.id,
            source_type=FundingSourceType.INTERNSHIP_STIPEND,
            provider_or_source="Research Lab Teaching Assistantship (Synthetic Demo)",
            amount=Decimal("8000.00"),
            frequency=FundingFrequency.MONTHLY,
            payment_regularity="REGULAR",
            expected_continuity="MEDIUM",
            evidence_provenance=EvidenceProvenance.SYNTHETIC_TEST_DATA,
            verification_status=VerificationStatus.UNVERIFIED,
            is_active=True,
        ))
        db.add(StudentFundingRecord(
            student_profile_id=student_prof.id,
            source_type=FundingSourceType.FAMILY_SUPPORT,
            provider_or_source="Monthly Family Allowance (Synthetic Demo)",
            support_category="LIVING_ALLOWANCE",
            amount=Decimal("6000.00"),
            frequency=FundingFrequency.MONTHLY,
            expected_continuity="MEDIUM",
            evidence_provenance=EvidenceProvenance.SYNTHETIC_TEST_DATA,
            verification_status=VerificationStatus.UNVERIFIED,
            is_active=True,
        ))
        db.add(StudentExpenseRecord(
            student_profile_id=student_prof.id,
            category=ExpenseCategory.LIVING,
            description="Hostel & mess charges",
            amount=Decimal("7500.00"),
            frequency=FundingFrequency.MONTHLY,
            is_debt_obligation=False,
            evidence_provenance=EvidenceProvenance.SYNTHETIC_TEST_DATA,
            verification_status=VerificationStatus.UNVERIFIED,
        ))
        db.add(StudentExpenseRecord(
            student_profile_id=student_prof.id,
            category=ExpenseCategory.EDUCATION,
            description="Books & lab fees",
            amount=Decimal("2000.00"),
            frequency=FundingFrequency.MONTHLY,
            is_debt_obligation=False,
            evidence_provenance=EvidenceProvenance.SYNTHETIC_TEST_DATA,
            verification_status=VerificationStatus.UNVERIFIED,
        ))
        db.add(StudentLiquidityRecord(
            student_profile_id=student_prof.id,
            reserve_type=LiquidityType.SAVINGS,
            description="Student savings reserve (Synthetic Demo)",
            balance=Decimal("28000.00"),
            evidence_provenance=EvidenceProvenance.SYNTHETIC_TEST_DATA,
            verification_status=VerificationStatus.UNVERIFIED,
        ))
        print(f"Seeded demo student profile & financial records for ({student_email}).")

    db.commit()
EOF

APP_PORT="${PORT:-8000}"
WORKERS="${UVICORN_WORKERS:-1}"
echo "Starting CREDORA FastAPI Application on port $APP_PORT (workers=$WORKERS)..."
if [ "${APP_ENV:-development}" = "production" ]; then
    exec uvicorn app.main:app --host 0.0.0.0 --port "$APP_PORT" --workers "$WORKERS" --proxy-headers --forwarded-allow-ips="${FORWARDED_ALLOW_IPS:-127.0.0.1}"
else
    exec uvicorn app.main:app --host 0.0.0.0 --port "$APP_PORT"
fi
