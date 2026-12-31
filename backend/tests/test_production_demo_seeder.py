"""Isolated transaction and integrity tests for the production demo seeder."""

import uuid

import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Register every model and its foreign-key metadata before create_all().
import app.models  # noqa: F401
from app.models import (
    ApplicantProfile,
    Application,
    AuditLog,
    Base,
    CreditAssessment,
    EvidenceProvenance,
    ModelVersion,
    StudentExpenseRecord,
    StudentFundingRecord,
    StudentLiquidityRecord,
    StudentProfile,
    User,
    VerificationStatus,
)
from scripts.seed_production_demo_data import (
    DEMO_APPLICANTS,
    FRONTEND_ACCOUNTS,
    REVIEWER_EMAIL,
    _run_seed_with_engine,
)


@pytest.fixture
def db_engine():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def session_factory(db_engine):
    return sessionmaker(bind=db_engine, autoflush=False, autocommit=False)


def add_active_model(session_factory, count=1):
    with session_factory() as db:
        for index in range(count):
            db.add(
                ModelVersion(
                    id=uuid.uuid4(),
                    model_name=f"test-model-{index}",
                    version="1.0.0",
                    algorithm="test",
                    is_active=True,
                )
            )
        db.commit()


def table_count(session_factory, model):
    with session_factory() as db:
        return db.scalar(select(func.count()).select_from(model))


def add_existing_audit(session_factory):
    with session_factory() as db:
        db.add(
            AuditLog(
                id=uuid.uuid4(),
                action="PRE_EXISTING_EVENT",
                entity_type="TEST",
                entity_id="preserve-this",
                audit_metadata={"preserve": True},
            )
        )
        db.commit()


def test_dry_run_rolls_back_every_insert_and_preserves_existing_audit(
    db_engine, session_factory, capsys
):
    add_active_model(session_factory)
    add_existing_audit(session_factory)

    _run_seed_with_engine(dry_run=True, engine=db_engine)

    output = capsys.readouterr().out
    assert "DRY-RUN PASSED" in output
    assert "transaction rolled back" in output

    assert table_count(session_factory, User) == 0
    assert table_count(session_factory, ApplicantProfile) == 0
    assert table_count(session_factory, Application) == 0
    assert table_count(session_factory, CreditAssessment) == 0
    assert table_count(session_factory, StudentProfile) == 0
    assert table_count(session_factory, StudentFundingRecord) == 0
    assert table_count(session_factory, StudentExpenseRecord) == 0
    assert table_count(session_factory, StudentLiquidityRecord) == 0

    assert table_count(session_factory, AuditLog) == 1
    with session_factory() as db:
        audit = db.scalar(
            select(AuditLog).where(AuditLog.entity_id == "preserve-this")
        )
        assert audit is not None
        assert audit.audit_metadata == {"preserve": True}


def test_commit_creates_expected_accounts_applications_and_synthetic_records(
    db_engine, session_factory, capsys
):
    add_active_model(session_factory)
    add_existing_audit(session_factory)

    _run_seed_with_engine(dry_run=False, engine=db_engine)

    output = capsys.readouterr().out
    assert "PRODUCTION DEMO SEED COMMITTED" in output

    student_applicants = sum(
        1 for item in DEMO_APPLICANTS
        if item["segment"].value == "STUDENT"
    )
    expected_student_profiles = student_applicants + 1
    expected_reviews = sum(1 for item in DEMO_APPLICANTS if item["review"])

    assert table_count(session_factory, User) == 19
    assert table_count(session_factory, ApplicantProfile) == 18
    assert table_count(session_factory, Application) == 18
    assert table_count(session_factory, CreditAssessment) == 18
    assert table_count(session_factory, StudentProfile) == expected_student_profiles

    assert table_count(session_factory, StudentFundingRecord) == (
        expected_student_profiles * 2
    )
    assert table_count(session_factory, StudentExpenseRecord) == (
        expected_student_profiles * 2
    )
    assert table_count(session_factory, StudentLiquidityRecord) == (
        expected_student_profiles
    )

    # One existing audit row must remain, alongside the newly generated events.
    assert table_count(session_factory, AuditLog) == (
        1 + 18 * 2 + expected_reviews
    )

    with session_factory() as db:
        emails = {
            email.lower()
            for email in db.scalars(select(User.email)).all()
        }
        expected_emails = {
            REVIEWER_EMAIL.lower(),
            *(account["email"].lower() for account in FRONTEND_ACCOUNTS),
            *(item["email"].lower() for item in DEMO_APPLICANTS),
        }
        assert emails == expected_emails

        student_records = (
            db.scalars(select(StudentFundingRecord)).all()
            + db.scalars(select(StudentExpenseRecord)).all()
            + db.scalars(select(StudentLiquidityRecord)).all()
        )
        assert len(student_records) == expected_student_profiles * 5

        for record in student_records:
            assert record.evidence_provenance == EvidenceProvenance.SYNTHETIC_TEST_DATA
            assert record.verification_status == VerificationStatus.UNVERIFIED
            assert record.evidence_reference.startswith("SYNTHETIC-DEMO:")

        existing_audit = db.scalar(
            select(AuditLog).where(AuditLog.entity_id == "preserve-this")
        )
        assert existing_audit is not None
        assert existing_audit.audit_metadata == {"preserve": True}


def test_existing_target_account_aborts_and_rolls_back(db_engine, session_factory):
    add_active_model(session_factory)

    with session_factory() as db:
        db.add(
            User(
                id=uuid.uuid4(),
                email="ARJUN.VERMA@EXAMPLE.COM",
                role="APPLICANT",
                is_active=True,
            )
        )
        db.commit()

    with pytest.raises(RuntimeError, match="already exist"):
        _run_seed_with_engine(dry_run=False, engine=db_engine)

    assert table_count(session_factory, User) == 1
    assert table_count(session_factory, ApplicantProfile) == 0
    assert table_count(session_factory, Application) == 0


@pytest.mark.parametrize("active_model_count", [0, 2])
def test_invalid_active_model_count_aborts_without_creating_accounts(
    db_engine, session_factory, active_model_count
):
    add_active_model(session_factory, count=active_model_count)

    with pytest.raises(RuntimeError, match="exactly one active model version"):
        _run_seed_with_engine(dry_run=False, engine=db_engine)

    assert table_count(session_factory, User) == 0
    assert table_count(session_factory, ApplicantProfile) == 0
    assert table_count(session_factory, Application) == 0
    assert table_count(session_factory, AuditLog) == 0


def test_public_entry_point_rejects_sqlite_before_transaction(
    db_engine, monkeypatch
):
    import scripts.seed_production_demo_data as seeder

    helper_called = False

    def forbidden_helper(**kwargs):
        nonlocal helper_called
        helper_called = True
        raise AssertionError("Transaction helper must not run for SQLite.")

    monkeypatch.setattr(seeder, "create_engine", lambda *args, **kwargs: db_engine)
    monkeypatch.setattr(seeder, "_run_seed_with_engine", forbidden_helper)

    with pytest.raises(RuntimeError, match="non-PostgreSQL"):
        seeder.run_seed(dry_run=True)

    assert helper_called is False
