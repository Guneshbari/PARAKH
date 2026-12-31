"""Segment 13 — PostgreSQL 16 Migration Lineage & Concurrency Verification.

Covers:
  - VERIFY-S02-04: Historical Alembic upgrade paths from e7f5b0c34d16 and f1a2b3c4d5e6 -> b2c3d4e5f6a7
  - VERIFY-S02-05: Multi-connection PostgreSQL 16 concurrency, barriers, unique/FK/check constraints, and rollback
"""
import os
import subprocess
import sys
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal
from pathlib import Path
from urllib.parse import urlparse, urlunparse

import psycopg
import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.core.security import hash_password
from app.models import (
    ApplicantProfile,
    ApplicantSegment,
    Application,
    ApplicationStatus,
    Consent,
    ConsentDataSource,
    ReviewOutcome,
    ReviewOutcomeType,
    User,
    UserRole,
)

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _sync_psycopg_dsn(url: str) -> str:
    """Convert SQLAlchemy postgresql+psycopg:// URL to standard postgresql:// DSN."""
    if url.startswith("postgresql+psycopg://"):
        return "postgresql://" + url[len("postgresql+psycopg://") :]
    return url


def _postgres_reachable() -> bool:
    try:
        with psycopg.connect(_sync_psycopg_dsn(settings.DATABASE_URL), connect_timeout=2) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        return True
    except Exception:
        return False


requires_live_postgres = pytest.mark.skipif(
    not _postgres_reachable(),
    reason="Live PostgreSQL 16 instance is required for Segment 13 verification tests",
)


def _replace_db_name(url: str, db_name: str) -> str:
    parsed = urlparse(url)
    return urlunparse(parsed._replace(path=f"/{db_name}"))


def _run_alembic(db_url: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["DATABASE_URL"] = db_url
    env.setdefault("APP_ENV", "development")
    env.setdefault("SECRET_KEY", "ci-only-ephemeral-secret-key-not-for-production-use-0123456789")
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", "alembic.ini", *args],
        cwd=str(BACKEND_DIR),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def _get_single_alembic_head() -> str:
    """Resolve the single authoritative Alembic head from alembic.ini."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    heads = ScriptDirectory.from_config(cfg).get_heads()
    assert len(heads) == 1, f"Expected exactly 1 Alembic head, got: {heads}"
    return heads[0]


def test_alembic_single_head_and_lineage_chain_through_priority3() -> None:
    """Offline regression test: verify single head and unbroken chain from predecessors through Priority 3."""
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    assert heads == ["b8c9d0e1f2a3"], f"Expected single head b8c9d0e1f2a3, got: {heads}"

    revs = [rev.revision for rev in script.walk_revisions()]
    for expected in ("e7f5b0c34d16", "f1a2b3c4d5e6", "a1b2c3d4e5f6", "b2c3d4e5f6a7", "c3d4e5f6a7b8", "d4e5f6a7b8c9", "e5f6a7b8c9d0", "f6a7b8c9d0e1", "a7b8c9d0e1f2", "b8c9d0e1f2a3"):
        assert expected in revs, f"Missing expected revision {expected} in Alembic walk_revisions"


@requires_live_postgres
@pytest.mark.parametrize("predecessor_rev", ["e7f5b0c34d16", "f1a2b3c4d5e6"])
def test_verify_s02_04_historical_migration_upgrade_from_predecessor(predecessor_rev: str) -> None:
    """VERIFY-S02-04: Upgrade disposable PG 16 DB from each predecessor head to current single head."""
    expected_head = _get_single_alembic_head()
    assert expected_head == "b8c9d0e1f2a3"
    base_dsn = _sync_psycopg_dsn(settings.DATABASE_URL)
    temp_db = f"credora_s13_{predecessor_rev}_{uuid.uuid4().hex[:8]}"
    temp_sa_url = _replace_db_name(settings.DATABASE_URL, temp_db)
    temp_dsn = _sync_psycopg_dsn(temp_sa_url)

    with psycopg.connect(base_dsn, autocommit=True) as admin_conn:
        with admin_conn.cursor() as cur:
            cur.execute(f'DROP DATABASE IF EXISTS "{temp_db}" WITH (FORCE)')
            cur.execute(f'CREATE DATABASE "{temp_db}"')

    try:
        # 1. Upgrade to the exact historical predecessor revision
        res_pre = _run_alembic(temp_sa_url, "upgrade", predecessor_rev)
        assert res_pre.returncode == 0, f"Predecessor upgrade {predecessor_rev} failed:\n{res_pre.stderr}"

        # 2. Seed representative records valid at this predecessor revision
        user_id = uuid.uuid4()
        profile_id = uuid.uuid4()
        app_id = uuid.uuid4()
        consent_id = uuid.uuid4()
        seeded_email = f"lineage-{predecessor_rev}-{uuid.uuid4().hex[:6]}@example.test"

        with psycopg.connect(temp_dsn) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO users (id, email, password_hash, role, is_active, created_at, updated_at) "
                    "VALUES (%s, %s, 'lineage-hash', 'APPLICANT', true, now(), now())",
                    (user_id, seeded_email),
                )
                if predecessor_rev == "e7f5b0c34d16":
                    cur.execute(
                        "INSERT INTO applicant_profiles (id, user_id, gig_work_type, created_at, updated_at) "
                        "VALUES (%s, %s, 'DELIVERY', now(), now())",
                        (profile_id, user_id),
                    )
                else:
                    cur.execute(
                        "INSERT INTO applicant_profiles (id, user_id, applicant_segment, gig_work_type, created_at, updated_at) "
                        "VALUES (%s, %s, 'GIG_WORKER', 'DELIVERY', now(), now())",
                        (profile_id, user_id),
                    )
                cur.execute(
                    "INSERT INTO applications (id, applicant_profile_id, status, requested_loan_amount, preferred_repayment_period, loan_purpose, created_at, updated_at) "
                    "VALUES (%s, %s, 'DRAFT', 12000.00, 6, 'Lineage test', now(), now())",
                    (app_id, profile_id),
                )
                cur.execute(
                    "INSERT INTO consents (id, application_id, applicant_profile_id, data_source, purpose, granted, granted_at, created_at, updated_at) "
                    "VALUES (%s, %s, %s, 'PLATFORM', 'Lineage consent', true, now(), now(), now())",
                    (consent_id, app_id, profile_id),
                )
            conn.commit()

        # 3. Upgrade from predecessor -> current single head (d4e5f6a7b8c9)
        res_head = _run_alembic(temp_sa_url, "upgrade", "head")
        assert res_head.returncode == 0, f"Upgrade head from {predecessor_rev} failed:\n{res_head.stderr}"

        # 4. Verify single head revision matches current Alembic head
        res_cur = _run_alembic(temp_sa_url, "current")
        assert res_cur.returncode == 0
        assert expected_head in res_cur.stdout, f"Expected {expected_head}, got: {res_cur.stdout}"

        # 5. Verify seeded records survived intact and schema constraints/tables are present
        with psycopg.connect(temp_dsn) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT email FROM users WHERE id = %s", (user_id,))
                row = cur.fetchone()
                assert row is not None and row[0] == seeded_email

                cur.execute("SELECT loan_purpose FROM applications WHERE id = %s", (app_id,))
                app_row = cur.fetchone()
                assert app_row is not None and app_row[0] == "Lineage test"

                cur.execute(
                    "SELECT table_name FROM information_schema.tables "
                    "WHERE table_schema = 'public' AND table_name IN "
                    "('document_requests', 'submitted_documents', 'student_profiles', 'operational_alerts', "
                    "'income_sources', 'income_events', 'income_simulation_runs', 'affordability_assessments')"
                )
                tables = {r[0] for r in cur.fetchall()}
                assert tables == {
                    "document_requests",
                    "submitted_documents",
                    "student_profiles",
                    "operational_alerts",
                    "income_sources",
                    "income_events",
                    "income_simulation_runs",
                    "affordability_assessments",
                }

                # Verify check_consent_has_owner is enforced post-upgrade
                try:
                    cur.execute(
                        "INSERT INTO consents (id, application_id, applicant_profile_id, data_source, purpose, granted, granted_at, created_at, updated_at) "
                        "VALUES (%s, NULL, NULL, 'PLATFORM', 'orphan', true, now(), now(), now())",
                        (uuid.uuid4(),),
                    )
                    raise AssertionError("Expected CheckViolation for orphan consent after upgrade")
                except psycopg.errors.CheckViolation as exc:
                    assert getattr(exc.diag, "constraint_name", None) == "check_consent_has_owner"
                    conn.rollback()
    finally:
        with psycopg.connect(base_dsn, autocommit=True) as admin_conn:
            with admin_conn.cursor() as cur:
                cur.execute(f'DROP DATABASE IF EXISTS "{temp_db}" WITH (FORCE)')


@requires_live_postgres
def test_verify_s02_05_concurrent_unique_email_and_consent_rollback() -> None:
    """VERIFY-S02-05: Concurrent unique constraint race + concurrent consent rollback isolation."""
    conc_engine = create_engine(settings.DATABASE_URL, pool_size=6, max_overflow=4, pool_pre_ping=True)
    SessionFactory = sessionmaker(bind=conc_engine, autocommit=False, autoflush=False)

    shared_email = f"concurrent-race-{uuid.uuid4().hex[:10]}@example.test"
    valid_user_id = uuid.uuid4()
    valid_profile_id = uuid.uuid4()
    created_user_ids: list[uuid.UUID] = []

    try:
        # 1. Two independent connections race to insert the exact same email behind a Barrier
        barrier_users = threading.Barrier(2)

        def create_duplicate_user(idx: int) -> str:
            with SessionFactory() as db:
                u = User(
                    id=uuid.uuid4(),
                    email=shared_email,
                    password_hash=hash_password("StrongPassword999!"),
                    role=UserRole.APPLICANT,
                    is_active=True,
                )
                db.add(u)
                barrier_users.wait(timeout=10)
                try:
                    db.commit()
                    created_user_ids.append(u.id)
                    return "COMMITTED"
                except IntegrityError:
                    db.rollback()
                    return "INTEGRITY_ERROR"

        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes = list(pool.map(create_duplicate_user, [0, 1]))

        assert sorted(outcomes) == ["COMMITTED", "INTEGRITY_ERROR"], f"Unexpected race outcomes: {outcomes}"

        with SessionFactory() as db:
            count = db.execute(select(User).where(User.email == shared_email)).scalars().all()
            assert len(count) == 1, f"Expected exactly 1 user row, found {len(count)}"

        # 2. Concurrent Consent write vs invalid Consent CheckViolation rollback
        with SessionFactory() as db:
            owner = User(
                id=valid_user_id,
                email=f"consent-owner-{uuid.uuid4().hex[:8]}@example.test",
                password_hash=hash_password("StrongPassword999!"),
                role=UserRole.APPLICANT,
                is_active=True,
            )
            profile = ApplicantProfile(
                id=valid_profile_id,
                user_id=valid_user_id,
                applicant_segment=ApplicantSegment.GIG_WORKER,
                gig_work_type="DELIVERY",
            )
            db.add_all([owner, profile])
            db.commit()
            created_user_ids.append(valid_user_id)

        barrier_consent = threading.Barrier(2)

        def consent_worker(should_fail: bool) -> str:
            with SessionFactory() as db:
                c = Consent(
                    id=uuid.uuid4(),
                    application_id=None,
                    applicant_profile_id=None if should_fail else valid_profile_id,
                    data_source=ConsentDataSource.PLATFORM,
                    purpose="Concurrent consent test",
                    granted=True,
                )
                db.add(c)
                barrier_consent.wait(timeout=10)
                try:
                    db.commit()
                    return "COMMITTED"
                except IntegrityError:
                    db.rollback()
                    return "ROLLED_BACK"

        with ThreadPoolExecutor(max_workers=2) as pool:
            c_outcomes = list(pool.map(consent_worker, [False, True]))

        assert c_outcomes == ["COMMITTED", "ROLLED_BACK"], f"Unexpected consent concurrency outcomes: {c_outcomes}"
        with SessionFactory() as db:
            persisted = db.execute(
                select(Consent).where(Consent.applicant_profile_id == valid_profile_id)
            ).scalars().all()
            assert len(persisted) == 1
    finally:
        with SessionFactory() as db:
            for uid in created_user_ids:
                db.execute(text("DELETE FROM consents WHERE applicant_profile_id IN (SELECT id FROM applicant_profiles WHERE user_id = :u)"), {"u": uid})
                db.execute(text("DELETE FROM applicant_profiles WHERE user_id = :u"), {"u": uid})
                db.execute(text("DELETE FROM users WHERE id = :u"), {"u": uid})
            db.commit()
        conc_engine.dispose()


@requires_live_postgres
def test_verify_s02_05_serialized_application_updates_and_reviews() -> None:
    """VERIFY-S02-05: Row-locked application updates and concurrent review submissions stay consistent."""
    conc_engine = create_engine(settings.DATABASE_URL, pool_size=6, max_overflow=4, pool_pre_ping=True)
    SessionFactory = sessionmaker(bind=conc_engine, autocommit=False, autoflush=False)

    applicant_uid = uuid.uuid4()
    reviewer_uid = uuid.uuid4()
    profile_id = uuid.uuid4()
    app_id = uuid.uuid4()

    try:
        with SessionFactory() as db:
            u_app = User(
                id=applicant_uid,
                email=f"conc-app-{uuid.uuid4().hex[:8]}@example.test",
                password_hash=hash_password("StrongPassword999!"),
                role=UserRole.APPLICANT,
                is_active=True,
            )
            u_rev = User(
                id=reviewer_uid,
                email=f"conc-rev-{uuid.uuid4().hex[:8]}@example.test",
                password_hash=hash_password("StrongPassword999!"),
                role=UserRole.REVIEWER,
                is_active=True,
            )
            prof = ApplicantProfile(
                id=profile_id,
                user_id=applicant_uid,
                applicant_segment=ApplicantSegment.STUDENT,
                gig_work_type=None,
            )
            app = Application(
                id=app_id,
                applicant_profile_id=profile_id,
                status=ApplicationStatus.UNDER_REVIEW,
                requested_loan_amount=Decimal("20000.00"),
                preferred_repayment_period=12,
                loan_purpose="Initial purpose",
            )
            db.add_all([u_app, u_rev, prof, app])
            db.commit()

        # 1. Two concurrent connections update the same application using SELECT ... FOR UPDATE
        barrier_app = threading.Barrier(2)

        def update_app_worker(new_amount: Decimal) -> Decimal:
            with SessionFactory() as db:
                barrier_app.wait(timeout=10)
                locked_app = db.execute(
                    select(Application).where(Application.id == app_id).with_for_update()
                ).scalar_one()
                locked_app.requested_loan_amount = locked_app.requested_loan_amount + new_amount
                db.commit()
                return locked_app.requested_loan_amount

        with ThreadPoolExecutor(max_workers=2) as pool:
            list(pool.map(update_app_worker, [Decimal("1000.00"), Decimal("2500.00")]))

        with SessionFactory() as db:
            final_app = db.execute(select(Application).where(Application.id == app_id)).scalar_one()
            assert final_app.requested_loan_amount == Decimal("23500.00"), (
                f"Lost update detected: expected 23500.00, got {final_app.requested_loan_amount}"
            )

        # 2. Two concurrent connections submit reviews on the same application behind a Barrier
        barrier_rev = threading.Barrier(2)

        def submit_review_worker(idx: int) -> str:
            with SessionFactory() as db:
                barrier_rev.wait(timeout=10)
                locked_app = db.execute(
                    select(Application).where(Application.id == app_id).with_for_update()
                ).scalar_one()
                if locked_app.status == ApplicationStatus.COMPLETED:
                    db.rollback()
                    return "SKIPPED_ALREADY_COMPLETED"
                rev = ReviewOutcome(
                    id=uuid.uuid4(),
                    application_id=app_id,
                    reviewer_id=reviewer_uid,
                    outcome=ReviewOutcomeType.REVIEWED,
                    notes=f"Concurrent review {idx}",
                )
                locked_app.status = ApplicationStatus.COMPLETED
                db.add(rev)
                db.commit()
                return "CREATED"

        with ThreadPoolExecutor(max_workers=2) as pool:
            rev_outcomes = list(pool.map(submit_review_worker, [0, 1]))

        assert sorted(rev_outcomes) == ["CREATED", "SKIPPED_ALREADY_COMPLETED"], (
            f"Expected serialized single review creation, got {rev_outcomes}"
        )
        with SessionFactory() as db:
            reviews = db.execute(
                select(ReviewOutcome).where(ReviewOutcome.application_id == app_id)
            ).scalars().all()
            assert len(reviews) == 1, f"Expected 1 review row, got {len(reviews)}"
            app_row = db.execute(select(Application).where(Application.id == app_id)).scalar_one()
            assert app_row.status == ApplicationStatus.COMPLETED
    finally:
        with SessionFactory() as db:
            db.execute(text("DELETE FROM review_outcomes WHERE application_id = :a"), {"a": app_id})
            db.execute(text("DELETE FROM applications WHERE id = :a"), {"a": app_id})
            db.execute(text("DELETE FROM applicant_profiles WHERE id = :p"), {"p": profile_id})
            db.execute(text("DELETE FROM users WHERE id IN (:u1, :u2)"), {"u1": applicant_uid, "u2": reviewer_uid})
            db.commit()
        conc_engine.dispose()
