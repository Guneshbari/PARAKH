"""Idempotent historical demo data seeder for local SQLite DB (/tmp/credora_local.db)."""
import os
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

sys.path.insert(0, os.path.abspath("backend"))

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.core.security import hash_password
from app.models.applicant import ApplicantProfile, ApplicantSegment
from app.models.application import Application, ApplicationStatus
from app.models.assessment import CreditAssessment, RiskLevel
from app.models.audit import AuditLog
from app.models.model_version import ModelVersion
from app.models.review import ReviewOutcome, ReviewOutcomeType
from app.models.student import StudentProfile
from app.models.user import User, UserRole

NOW = datetime.now(timezone.utc)

# 10 Gig Worker Applicants + 6 Student Applicants = 16 realistic historical profiles
DEMO_APPLICANTS = [
    # --- GIG WORKERS (10) ---
    {
        "email": "ravi.kulkarni@demo.credora.example",
        "full_name": "Ravi Kulkarni",
        "segment": ApplicantSegment.GIG_WORKER,
        "gig_work_type": "Swiggy & Zomato Delivery Partner",
        "years_working": Decimal("3.2"),
        "avg_days": 26,
        "purpose": "EV Scooter Battery Replacement",
        "amount": Decimal("42000.00"),
        "tenure": 18,
        "status": ApplicationStatus.COMPLETED,
        "days_ago": 148,
        "score": 782,
        "prob": Decimal("0.1120"),
        "risk": RiskLevel.LOWER,
        "confidence": Decimal("0.9100"),
        "dti": Decimal("0.1850"),
        "util": Decimal("0.2200"),
        "stability": Decimal("0.8800"),
        "reliability": Decimal("0.9400"),
        "review": (ReviewOutcomeType.REVIEWED, "Strong 3-year multi-platform payout consistency with low existing EMI burden."),
    },
    {
        "email": "meena.patel@demo.credora.example",
        "full_name": "Meena Patel",
        "segment": ApplicantSegment.GIG_WORKER,
        "gig_work_type": "Urban Company Home Services",
        "years_working": Decimal("2.5"),
        "avg_days": 24,
        "purpose": "Salon & Spa Equipment Kit",
        "amount": Decimal("35000.00"),
        "tenure": 12,
        "status": ApplicationStatus.COMPLETED,
        "days_ago": 132,
        "score": 748,
        "prob": Decimal("0.1640"),
        "risk": RiskLevel.LOWER,
        "confidence": Decimal("0.8700"),
        "dti": Decimal("0.2400"),
        "util": Decimal("0.3100"),
        "stability": Decimal("0.8200"),
        "reliability": Decimal("0.9000"),
        "review": (ReviewOutcomeType.REVIEWED, "Consistent booking volume and verified weekly settlements. Low risk profile."),
    },
    {
        "email": "imran.shaikh@demo.credora.example",
        "full_name": "Imran Shaikh",
        "segment": ApplicantSegment.GIG_WORKER,
        "gig_work_type": "Uber & Ola Cab Driver",
        "years_working": Decimal("4.0"),
        "avg_days": 27,
        "purpose": "Vehicle Maintenance & Insurance",
        "amount": Decimal("65000.00"),
        "tenure": 24,
        "status": ApplicationStatus.COMPLETED,
        "days_ago": 115,
        "score": 694,
        "prob": Decimal("0.2810"),
        "risk": RiskLevel.MODERATE,
        "confidence": Decimal("0.8400"),
        "dti": Decimal("0.3650"),
        "util": Decimal("0.4400"),
        "stability": Decimal("0.7100"),
        "reliability": Decimal("0.8100"),
        "review": (ReviewOutcomeType.REVIEWED, "Moderate fuel/maintenance cost volatility; stress residual remains positive for 24m tenure."),
    },
    {
        "email": "kavita.nair@demo.credora.example",
        "full_name": "Kavita Nair",
        "segment": ApplicantSegment.GIG_WORKER,
        "gig_work_type": "Freelance UI/UX Designer",
        "years_working": Decimal("2.1"),
        "avg_days": 20,
        "purpose": "Laptop Upgrade for Client Work",
        "amount": Decimal("85000.00"),
        "tenure": 18,
        "status": ApplicationStatus.ASSESSED,
        "days_ago": 98,
        "score": 725,
        "prob": Decimal("0.2150"),
        "risk": RiskLevel.MODERATE,
        "confidence": Decimal("0.7900"),
        "dti": Decimal("0.2700"),
        "util": Decimal("0.2900"),
        "stability": Decimal("0.6800"),
        "reliability": Decimal("0.8600"),
        "review": None,
    },
    {
        "email": "suresh.yadav@demo.credora.example",
        "full_name": "Suresh Yadav",
        "segment": ApplicantSegment.GIG_WORKER,
        "gig_work_type": "Porter & Blinkit Logistics",
        "years_working": Decimal("1.4"),
        "avg_days": 25,
        "purpose": "Cargo E-Rickshaw Down Payment",
        "amount": Decimal("95000.00"),
        "tenure": 30,
        "status": ApplicationStatus.MANUAL_REVIEW,
        "days_ago": 81,
        "score": 598,
        "prob": Decimal("0.4820"),
        "risk": RiskLevel.HIGHER,
        "confidence": Decimal("0.7600"),
        "dti": Decimal("0.5100"),
        "util": Decimal("0.6400"),
        "stability": Decimal("0.5200"),
        "reliability": Decimal("0.6500"),
        "review": (ReviewOutcomeType.ESCALATED, "High debt-to-income ratio (51%) relative to stress-scenario earnings. Escalated for senior review."),
    },
    {
        "email": "deepak.verma@demo.credora.example",
        "full_name": "Deepak Verma",
        "segment": ApplicantSegment.GIG_WORKER,
        "gig_work_type": "Dunzo & Zepto Express Courier",
        "years_working": Decimal("0.8"),
        "avg_days": 19,
        "purpose": "Two-Wheeler Repair & Tyres",
        "amount": Decimal("22000.00"),
        "tenure": 9,
        "status": ApplicationStatus.MANUAL_REVIEW,
        "days_ago": 64,
        "score": 612,
        "prob": Decimal("0.4350"),
        "risk": RiskLevel.HIGHER,
        "confidence": Decimal("0.6900"),
        "dti": Decimal("0.4200"),
        "util": Decimal("0.5800"),
        "stability": Decimal("0.5600"),
        "reliability": Decimal("0.6800"),
        "review": (ReviewOutcomeType.ADDITIONAL_INFORMATION_REQUIRED, "Requested additional 60 days of platform payout statements to verify seasonal stability."),
    },
    {
        "email": "anita.deshmukh@demo.credora.example",
        "full_name": "Anita Deshmukh",
        "segment": ApplicantSegment.GIG_WORKER,
        "gig_work_type": "Home Catering & Cloud Kitchen",
        "years_working": Decimal("3.8"),
        "avg_days": 26,
        "purpose": "Commercial Oven & Packaging Stock",
        "amount": Decimal("55000.00"),
        "tenure": 18,
        "status": ApplicationStatus.COMPLETED,
        "days_ago": 49,
        "score": 765,
        "prob": Decimal("0.1380"),
        "risk": RiskLevel.LOWER,
        "confidence": Decimal("0.8900"),
        "dti": Decimal("0.2150"),
        "util": Decimal("0.2600"),
        "stability": Decimal("0.8500"),
        "reliability": Decimal("0.9200"),
        "review": (ReviewOutcomeType.REVIEWED, "Verified repeat B2B tiffin contracts and strong liquid reserve buffer."),
    },
    {
        "email": "vikram.joshi@demo.credora.example",
        "full_name": "Vikram Joshi",
        "segment": ApplicantSegment.GIG_WORKER,
        "gig_work_type": "Rapido Bike Taxi Captain",
        "years_working": Decimal("1.9"),
        "avg_days": 23,
        "purpose": "Fuel Card & Minor Overhaul",
        "amount": Decimal("18000.00"),
        "tenure": 12,
        "status": ApplicationStatus.UNDER_REVIEW,
        "days_ago": 31,
        "score": 668,
        "prob": Decimal("0.3240"),
        "risk": RiskLevel.MODERATE,
        "confidence": Decimal("0.8100"),
        "dti": Decimal("0.3300"),
        "util": Decimal("0.4100"),
        "stability": Decimal("0.6600"),
        "reliability": Decimal("0.7800"),
        "review": None,
    },
    {
        "email": "farhan.ali@demo.credora.example",
        "full_name": "Farhan Ali",
        "segment": ApplicantSegment.GIG_WORKER,
        "gig_work_type": "Freelance Video Editor",
        "years_working": Decimal("2.8"),
        "avg_days": 22,
        "purpose": "Studio Monitor & GPU Workstation",
        "amount": Decimal("72000.00"),
        "tenure": 18,
        "status": ApplicationStatus.COMPLETED,
        "days_ago": 18,
        "score": 738,
        "prob": Decimal("0.1890"),
        "risk": RiskLevel.LOWER,
        "confidence": Decimal("0.8300"),
        "dti": Decimal("0.2500"),
        "util": Decimal("0.3000"),
        "stability": Decimal("0.7700"),
        "reliability": Decimal("0.8800"),
        "review": (ReviewOutcomeType.REVIEWED, "Consistent international retainer invoices with documented bank credits."),
    },
    {
        "email": "manoj.tiwari@demo.credora.example",
        "full_name": "Manoj Tiwari",
        "segment": ApplicantSegment.GIG_WORKER,
        "gig_work_type": "Daily-Wage Electrician & Contractor",
        "years_working": Decimal("5.1"),
        "avg_days": 24,
        "purpose": "Testing Tools & Inverter Setup",
        "amount": Decimal("28000.00"),
        "tenure": 12,
        "status": ApplicationStatus.ASSESSED,
        "days_ago": 7,
        "score": 706,
        "prob": Decimal("0.2490"),
        "risk": RiskLevel.MODERATE,
        "confidence": Decimal("0.8000"),
        "dti": Decimal("0.2950"),
        "util": Decimal("0.3500"),
        "stability": Decimal("0.7300"),
        "reliability": Decimal("0.8400"),
        "review": None,
    },

    # --- STUDENTS (6) ---
    {
        "email": "ananya.rao@demo.credora.example",
        "full_name": "Ananya Rao",
        "segment": ApplicantSegment.STUDENT,
        "institution": "IIIT Hyderabad",
        "course": "B.Tech Computer Science",
        "degree": "B.Tech",
        "year": 4,
        "semester": 7,
        "city": "Hyderabad",
        "repayment_source": "Research Internship Stipend & Scholarship",
        "purpose": "Semester Tuition & Research Hardware",
        "amount": Decimal("45000.00"),
        "tenure": 18,
        "status": ApplicationStatus.COMPLETED,
        "days_ago": 124,
        "score": 774,
        "prob": Decimal("0.1250"),
        "risk": RiskLevel.LOWER,
        "confidence": Decimal("0.9200"),
        "dti": Decimal("0.1600"),
        "util": Decimal("0.1800"),
        "stability": Decimal("0.8900"),
        "reliability": Decimal("0.9500"),
        "review": (ReviewOutcomeType.REVIEWED, "Verified institute scholarship and active stipend credits. Clear student deterministic pass."),
    },
    {
        "email": "rohan.mehta@demo.credora.example",
        "full_name": "Rohan Mehta",
        "segment": ApplicantSegment.STUDENT,
        "institution": "BITS Pilani",
        "course": "M.Sc Economics & CS",
        "degree": "M.Sc",
        "year": 3,
        "semester": 6,
        "city": "Pilani",
        "repayment_source": "Family Support & Teaching Assistantship",
        "purpose": "Laptop & Exam Registration Fees",
        "amount": Decimal("38000.00"),
        "tenure": 12,
        "status": ApplicationStatus.COMPLETED,
        "days_ago": 89,
        "score": 731,
        "prob": Decimal("0.1980"),
        "risk": RiskLevel.LOWER,
        "confidence": Decimal("0.8600"),
        "dti": Decimal("0.2200"),
        "util": Decimal("0.2500"),
        "stability": Decimal("0.8100"),
        "reliability": Decimal("0.8900"),
        "review": (ReviewOutcomeType.REVIEWED, "Consistent monthly family allowance and verified TA stipend."),
    },
    {
        "email": "sneha.iyer@demo.credora.example",
        "full_name": "Sneha Iyer",
        "segment": ApplicantSegment.STUDENT,
        "institution": "NIT Trichy",
        "course": "B.Tech Electronics",
        "degree": "B.Tech",
        "year": 3,
        "semester": 5,
        "city": "Tiruchirappalli",
        "repayment_source": "Merit Scholarship & Part-Time Tutoring",
        "purpose": "Hostel & Lab Component Expenses",
        "amount": Decimal("25000.00"),
        "tenure": 12,
        "status": ApplicationStatus.UNDER_REVIEW,
        "days_ago": 54,
        "score": 688,
        "prob": Decimal("0.2760"),
        "risk": RiskLevel.MODERATE,
        "confidence": Decimal("0.8100"),
        "dti": Decimal("0.3100"),
        "util": Decimal("0.3400"),
        "stability": Decimal("0.7400"),
        "reliability": Decimal("0.8300"),
        "review": None,
    },
    {
        "email": "aditya.kale@demo.credora.example",
        "full_name": "Aditya Kale",
        "segment": ApplicantSegment.STUDENT,
        "institution": "COEP Technological University",
        "course": "B.Tech Mechanical Engineering",
        "degree": "B.Tech",
        "year": 2,
        "semester": 4,
        "city": "Pune",
        "repayment_source": "Family Support",
        "purpose": "CAD Workstation & Certification Course",
        "amount": Decimal("32000.00"),
        "tenure": 15,
        "status": ApplicationStatus.MANUAL_REVIEW,
        "days_ago": 37,
        "score": 635,
        "prob": Decimal("0.3890"),
        "risk": RiskLevel.MODERATE,
        "confidence": Decimal("0.7200"),
        "dti": Decimal("0.3900"),
        "util": Decimal("0.4500"),
        "stability": Decimal("0.6400"),
        "reliability": Decimal("0.7400"),
        "review": (ReviewOutcomeType.ADDITIONAL_INFORMATION_REQUIRED, "Requested updated scholarship confirmation letter and recent bank reserve statement."),
    },
    {
        "email": "priya.nambiar@demo.credora.example",
        "full_name": "Priya Nambiar",
        "segment": ApplicantSegment.STUDENT,
        "institution": "Delhi University (SRCC)",
        "course": "B.Com (Hons)",
        "degree": "B.Com",
        "year": 3,
        "semester": 5,
        "city": "New Delhi",
        "repayment_source": "Part-Time Content Writing & Family Support",
        "purpose": "Professional Certification & Study Material",
        "amount": Decimal("15000.00"),
        "tenure": 9,
        "status": ApplicationStatus.COMPLETED,
        "days_ago": 22,
        "score": 756,
        "prob": Decimal("0.1520"),
        "risk": RiskLevel.LOWER,
        "confidence": Decimal("0.8800"),
        "dti": Decimal("0.1950"),
        "util": Decimal("0.2100"),
        "stability": Decimal("0.8400"),
        "reliability": Decimal("0.9100"),
        "review": (ReviewOutcomeType.REVIEWED, "Low requested amount relative to verified reserve and recurring writing income."),
    },
    {
        "email": "karthik.reddy@demo.credora.example",
        "full_name": "Karthik Reddy",
        "segment": ApplicantSegment.STUDENT,
        "institution": "VIT Vellore",
        "course": "M.Tech Data Science",
        "degree": "M.Tech",
        "year": 2,
        "semester": 3,
        "city": "Vellore",
        "repayment_source": "GATE Stipend",
        "purpose": "Cloud Compute Credits & Thesis Travel",
        "amount": Decimal("20000.00"),
        "tenure": 12,
        "status": ApplicationStatus.ASSESSED,
        "days_ago": 5,
        "score": 718,
        "prob": Decimal("0.2240"),
        "risk": RiskLevel.MODERATE,
        "confidence": Decimal("0.8300"),
        "dti": Decimal("0.2600"),
        "util": Decimal("0.2800"),
        "stability": Decimal("0.7900"),
        "reliability": Decimal("0.8700"),
        "review": None,
    },
]


def seed() -> None:
    db_url = os.environ.get("DATABASE_URL", "sqlite:////tmp/credora_local.db")
    connect_args = {"check_same_thread": False} if db_url.startswith("sqlite") else {}
    engine = create_engine(db_url, connect_args=connect_args)
    session_local = sessionmaker(
        bind=engine, autoflush=False, autocommit=False
    )
    db = session_local()
    try:
        # Locate reviewer user and active model version
        reviewer = db.scalar(select(User).where(User.email == "reviewer@parakh.internal"))
        if not reviewer:
            raise RuntimeError("reviewer@parakh.internal not found — seed base users first.")

        model_version = db.scalar(
            select(ModelVersion).where(ModelVersion.is_active.is_(True))
        )
        if not model_version:
            model_version = db.scalar(select(ModelVersion))
        if not model_version:
            raise RuntimeError("No ModelVersion found in DB.")

        pw_hash = hash_password("Password123!")
        created_count = 0
        skipped_count = 0

        for item in DEMO_APPLICANTS:
            existing_user = db.scalar(select(User).where(User.email == item["email"]))
            if existing_user:
                skipped_count += 1
                continue

            ts = NOW - timedelta(days=item["days_ago"])
            assessed_ts = ts + timedelta(hours=3)
            reviewed_ts = ts + timedelta(days=1, hours=2)

            user = User(
                id=uuid.uuid4(),
                email=item["email"],
                password_hash=pw_hash,
                role=UserRole.APPLICANT,
                is_active=True,
                created_at=ts,
                updated_at=ts,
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
                created_at=ts,
                updated_at=ts,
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
                    created_at=ts,
                    updated_at=ts,
                )
                db.add(student)
                db.flush()

            app = Application(
                id=uuid.uuid4(),
                applicant_profile_id=profile.id,
                requested_loan_amount=item["amount"],
                loan_purpose=item["purpose"],
                preferred_repayment_period=item["tenure"],
                status=item["status"],
                created_at=ts,
                updated_at=reviewed_ts if item["review"] else assessed_ts,
            )
            db.add(app)
            db.flush()

            assessment = CreditAssessment(
                id=uuid.uuid4(),
                application_id=app.id,
                model_version_id=model_version.id,
                credit_score=item["score"],
                risk_probability=item["prob"],
                risk_level=item["risk"],
                confidence=item["confidence"],
                debt_to_income=item["dti"],
                utilization=item["util"],
                income_stability=item["stability"],
                repayment_reliability=item["reliability"],
                assessment_status="COMPLETED",
                assessed_at=assessed_ts,
                explanation={
                    "segment": item["segment"].value,
                    "policy_version": (
                        "credora-student-deterministic v1.2.0"
                        if item["segment"] == ApplicantSegment.STUDENT
                        else "volatility-aware-lightgbm v1.0.0"
                    ),
                    "summary": (
                        f"Historical demo assessment for {item['full_name']} "
                        f"({item['segment'].value}) with score {item['score']} "
                        f"and risk tier {item['risk'].value}."
                    ),
                    "top_factors": [
                        {"feature": "income_stability", "impact": round(float(item["stability"]) - 0.5, 3)},
                        {"feature": "debt_to_income", "impact": round(0.35 - float(item["dti"]), 3)},
                        {"feature": "repayment_reliability", "impact": round(float(item["reliability"]) - 0.6, 3)},
                    ],
                },
            )
            db.add(assessment)
            db.flush()

            db.add(
                AuditLog(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    application_id=app.id,
                    action="APPLICATION_SUBMITTED",
                    entity_type="APPLICATION",
                    entity_id=str(app.id),
                    audit_metadata={"applicant_name": item["full_name"], "requested_amount": float(item["amount"]), "segment": item["segment"].value},
                    created_at=ts,
                )
            )
            db.add(
                AuditLog(
                    id=uuid.uuid4(),
                    user_id=user.id,
                    application_id=app.id,
                    action="ASSESSMENT_COMPLETED",
                    entity_type="ASSESSMENT",
                    entity_id=str(assessment.id),
                    audit_metadata={"applicant_name": item["full_name"], "credit_score": item["score"], "risk_level": item["risk"].value},
                    created_at=assessed_ts,
                )
            )

            if item["review"]:
                outcome_type, notes = item["review"]
                review = ReviewOutcome(
                    id=uuid.uuid4(),
                    application_id=app.id,
                    reviewer_id=reviewer.id,
                    outcome=outcome_type,
                    notes=notes,
                    created_at=reviewed_ts,
                    updated_at=reviewed_ts,
                )
                db.add(review)
                db.flush()

                db.add(
                    AuditLog(
                        id=uuid.uuid4(),
                        user_id=reviewer.id,
                        application_id=app.id,
                        action="REVIEW_OUTCOME_RECORDED",
                        entity_type="REVIEW",
                        entity_id=str(review.id),
                        audit_metadata={"applicant_name": item["full_name"], "outcome": outcome_type.value, "notes": notes},
                        created_at=reviewed_ts,
                    )
                )

            created_count += 1

        db.commit()
        print(f"Seeded {created_count} new historical demo applicants ({skipped_count} already existed).")
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()
        engine.dispose()


if __name__ == "__main__":
    seed()
