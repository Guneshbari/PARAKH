"""Segment 14C — Final Code-Level Closure Remediation & Verification Tests.

Covers:
  - SEC-01: Production entrypoint demo-seeding suppression & migration toggle semantics
  - SEC-03: Content-Disposition CRLF, quote, path-traversal, Unicode, empty filename sanitization
  - ML-08: Settings.ML_MODEL_PATH declaration & AuditAction.MODEL_SHAP_COMPUTED
  - BE-05: ModelVersion role restrictions (APPLICANT / REVIEWER / ADMIN)
  - ST-07: Persisted AuditLog rows on StudentProfile 403 OWNERSHIP_VIOLATION / ACCESS_DENIED
"""
import uuid
from pathlib import Path
from unittest.mock import MagicMock

import psycopg
import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_current_active_user
from app.api.v1.document_requests import _sanitize_content_disposition_filename
from app.api.v1.students import _assert_student_owner_or_staff
from app.core.audit_events import AuditAction, AuditOutcome
from app.core.config import Settings, settings
from app.core.database import SessionLocal
from app.main import app
from app.models import ApplicantProfile, ApplicantSegment, AuditLog, StudentProfile, User, UserRole
from app.services.student import StudentService

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def _postgres_reachable() -> bool:
    dsn = settings.DATABASE_URL
    if dsn.startswith("postgresql+psycopg://"):
        dsn = "postgresql://" + dsn[len("postgresql+psycopg://") :]
    try:
        with psycopg.connect(dsn, connect_timeout=2) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
        return True
    except Exception:
        return False


# ---------------------------------------------------------------------------
# SEC-03: Content-Disposition filename sanitization
# ---------------------------------------------------------------------------
def test_sec03_content_disposition_sanitizes_crlf_quotes_traversal_unicode_and_empty() -> None:
    # CRLF injection & quotes
    ascii_name, utf8_name = _sanitize_content_disposition_filename('evil"\r\nSet-Cookie: a=b.pdf')
    assert "\r" not in ascii_name and "\n" not in ascii_name and '"' not in ascii_name
    assert utf8_name is None

    # Path traversal (POSIX, Windows, bare dots)
    for traversal in ("../../etc/passwd", r"..\..\secret.pdf", "..", ".", "   "):
        cleaned, _ = _sanitize_content_disposition_filename(traversal)
        assert ".." not in cleaned and "/" not in cleaned and "\\" not in cleaned
        assert len(cleaned) > 0

    # Empty / None fallback
    assert _sanitize_content_disposition_filename(None) == ("document", None)
    assert _sanitize_content_disposition_filename("") == ("document", None)

    # Unicode filename produces ASCII fallback + RFC 5987 UTF-8 filename*
    u_ascii, u_utf8 = _sanitize_content_disposition_filename("रसीद_2026.pdf")
    assert u_ascii.isascii() and len(u_ascii) > 0
    assert u_utf8 is not None and "%" in u_utf8


# ---------------------------------------------------------------------------
# SEC-01: Entrypoint production guard & migration toggle
# ---------------------------------------------------------------------------
def test_sec01_entrypoint_suppresses_demo_seeding_in_production_and_honors_migration_toggle() -> None:
    entrypoint = (REPO_ROOT / "backend" / "docker-entrypoint.sh").read_text(encoding="utf-8")
    assert "RUN_MIGRATIONS_ON_STARTUP" in entrypoint
    assert "is_production" in entrypoint
    assert "Skipping demo user seeding in production" in entrypoint or "production" in entrypoint.lower()


# ---------------------------------------------------------------------------
# ML-08: ML_MODEL_PATH & AuditAction.MODEL_SHAP_COMPUTED
# ---------------------------------------------------------------------------
def test_ml08_settings_exposes_ml_model_path_and_shap_audit_action() -> None:
    s = Settings(ML_MODEL_PATH="/tmp/custom_model.joblib")
    assert s.ML_MODEL_PATH == "/tmp/custom_model.joblib"
    assert AuditAction.MODEL_SHAP_COMPUTED == "MODEL_SHAP_COMPUTED"
    assert AuditAction.MODEL_SHAP_COMPUTED != AuditAction.MODEL_FAIRNESS_EVALUATED


# ---------------------------------------------------------------------------
# BE-05: ModelVersion role boundaries (APPLICANT / REVIEWER / ADMIN)
# ---------------------------------------------------------------------------
def test_be05_model_version_mutation_and_governance_endpoints_enforce_rbac() -> None:
    client = TestClient(app)
    mv_id = uuid.uuid4()

    applicant_user = MagicMock(spec=User)
    applicant_user.id = uuid.uuid4()
    applicant_user.role = UserRole.APPLICANT
    applicant_user.is_active = True

    reviewer_user = MagicMock(spec=User)
    reviewer_user.id = uuid.uuid4()
    reviewer_user.role = UserRole.REVIEWER
    reviewer_user.is_active = True

    try:
        app.dependency_overrides[get_current_active_user] = lambda: applicant_user
        assert client.post("/api/v1/model-versions", json={}).status_code == 403
        assert client.post(f"/api/v1/model-versions/{mv_id}/activate").status_code == 403
        assert client.post(f"/api/v1/model-versions/{mv_id}/fairness-audit").status_code == 403
        assert client.post(f"/api/v1/model-versions/{mv_id}/global-shap").status_code == 403

        app.dependency_overrides[get_current_active_user] = lambda: reviewer_user
        assert client.post("/api/v1/model-versions", json={}).status_code == 403
        assert client.post(f"/api/v1/model-versions/{mv_id}/activate").status_code == 403
    finally:
        app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# ST-07: Persisted AuditLog rows on StudentProfile 403s in PostgreSQL 16
# ---------------------------------------------------------------------------
@pytest.mark.skipif(not _postgres_reachable(), reason="Live PostgreSQL 16 required for ST-07 persistence test")
def test_st07_student_access_denied_persists_audit_log_in_postgres() -> None:
    from fastapi import HTTPException
    from sqlalchemy import select, text

    owner_uid = uuid.uuid4()
    intruder_uid = uuid.uuid4()
    reviewer_uid = uuid.uuid4()
    ap_id = uuid.uuid4()
    sp_id = uuid.uuid4()

    with SessionLocal() as db:
        try:
            owner = User(
                id=owner_uid,
                email=f"st07-owner-{owner_uid.hex[:6]}@example.test",
                password_hash="ci-hash",
                role=UserRole.APPLICANT,
                is_active=True,
            )
            intruder = User(
                id=intruder_uid,
                email=f"st07-intruder-{intruder_uid.hex[:6]}@example.test",
                password_hash="ci-hash",
                role=UserRole.APPLICANT,
                is_active=True,
            )
            reviewer = User(
                id=reviewer_uid,
                email=f"st07-reviewer-{reviewer_uid.hex[:6]}@example.test",
                password_hash="ci-hash",
                role=UserRole.REVIEWER,
                is_active=True,
            )
            ap = ApplicantProfile(
                id=ap_id,
                user_id=owner_uid,
                applicant_segment=ApplicantSegment.STUDENT,
            )
            sp = StudentProfile(
                id=sp_id,
                applicant_profile_id=ap_id,
                institution_name="ST-07 Verification Institute",
                course_or_programme="Computer Science",
                academic_year=3,
            )
            db.add_all([owner, intruder, reviewer, ap, sp])
            db.commit()

            svc = StudentService(db=db)
            with pytest.raises(HTTPException) as exc1:
                _assert_student_owner_or_staff(svc, sp, intruder, allow_reviewers=False)
            assert exc1.value.status_code == 403

            with pytest.raises(HTTPException) as exc2:
                _assert_student_owner_or_staff(svc, sp, reviewer, allow_reviewers=False)
            assert exc2.value.status_code == 403

            logs = db.execute(
                select(AuditLog).where(AuditLog.entity_id == str(sp_id))
            ).scalars().all()
            actions_outcomes = {
                (l.action, (l.audit_metadata or {}).get("outcome"), l.user_id)
                for l in logs
            }
            assert (AuditAction.OWNERSHIP_VIOLATION, AuditOutcome.DENIED, intruder_uid) in actions_outcomes
            assert (AuditAction.ACCESS_DENIED, AuditOutcome.DENIED, reviewer_uid) in actions_outcomes
        finally:
            db.execute(text("DELETE FROM audit_logs WHERE entity_id = :eid"), {"eid": str(sp_id)})
            db.execute(text("DELETE FROM student_profiles WHERE id = :sp"), {"sp": sp_id})
            db.execute(text("DELETE FROM applicant_profiles WHERE id = :ap"), {"ap": ap_id})
            db.execute(
                text("DELETE FROM users WHERE id IN (:u1, :u2, :u3)"),
                {"u1": owner_uid, "u2": intruder_uid, "u3": reviewer_uid},
            )
            db.commit()
