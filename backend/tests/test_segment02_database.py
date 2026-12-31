"""Segment 02 database, migration, model-relationship, and pooling regression tests."""
from pathlib import Path
import subprocess
import sys

from alembic.config import Config
from alembic.script import ScriptDirectory
from sqlalchemy import CheckConstraint

from app.core.config import settings
from app.core.database import engine
from app.models import (
    AllowedFileType,
    ApplicantProfile,
    Application,
    AuditLog,
    Base,
    Consent,
    ConsentPreference,
    CreditAssessment,
    DocumentRequest,
    DocumentRequestStatus,
    DocumentType,
    FinancialSignal,
    ModelVersion,
    OperationalAlert,
    ReviewOutcome,
    StudentExpenseRecord,
    StudentFundingRecord,
    StudentLiquidityRecord,
    StudentProfile,
    SubmittedDocument,
    User,
)


def test_models_package_exports_all_domain_entities():
    """BE-01: Verify app.models exports both document and student/governance models."""
    for cls in (
        User,
        ApplicantProfile,
        Application,
        Consent,
        ConsentPreference,
        FinancialSignal,
        CreditAssessment,
        ModelVersion,
        OperationalAlert,
        ReviewOutcome,
        AuditLog,
        DocumentRequest,
        DocumentType,
        AllowedFileType,
        DocumentRequestStatus,
        SubmittedDocument,
        StudentProfile,
        StudentFundingRecord,
        StudentExpenseRecord,
        StudentLiquidityRecord,
    ):
        assert cls is not None


def test_alembic_has_single_head_after_merge():
    """DB-01: Verify Alembic revision graph has exactly 1 head after merging branches."""
    backend_dir = Path(__file__).resolve().parent.parent
    cfg = Config(str(backend_dir / "alembic.ini"))
    script = ScriptDirectory.from_config(cfg)
    heads = script.get_heads()
    assert heads == ["d4e5f6a7b8c9"], f"Expected single head d4e5f6a7b8c9, got {heads}"


def test_alembic_offline_sql_includes_all_tables_and_consent_check():
    """DB-01 / DB-04: Verify offline DDL emits all domain tables and check_consent_has_owner."""
    backend_dir = Path(__file__).resolve().parent.parent
    result = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "base:head", "--sql"],
        cwd=str(backend_dir),
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    sql = result.stdout
    for table in (
        "users",
        "applicant_profiles",
        "applications",
        "consents",
        "applicant_consent_preferences",
        "financial_signals",
        "model_versions",
        "credit_assessments",
        "review_outcomes",
        "audit_logs",
        "document_requests",
        "submitted_documents",
        "operational_alerts",
        "student_profiles",
        "student_funding_records",
        "student_expense_records",
        "student_liquidity_records",
    ):
        assert f"CREATE TABLE {table}" in sql, f"Missing CREATE TABLE {table}"
    assert "check_consent_has_owner" in sql


def test_application_operational_alerts_relationship_preserves_history():
    """DB-02: ORM relationship must match DB ON DELETE SET NULL (no delete-orphan cascade)."""
    rel = Application.__mapper__.relationships["operational_alerts"]
    assert "delete" not in rel.cascade
    assert "delete-orphan" not in rel.cascade
    assert rel.passive_deletes is True

    fk = list(OperationalAlert.__table__.c.application_id.foreign_keys)[0]
    assert fk.ondelete == "SET NULL"
    assert OperationalAlert.__table__.c.application_id.nullable is True


def test_submitted_document_back_populates_writable_collection():
    """DB-03: SubmittedDocument.document_request must back_populate writable submitted_documents."""
    rel = SubmittedDocument.__mapper__.relationships["document_request"]
    assert rel.back_populates == "submitted_documents"
    parent_rel = DocumentRequest.__mapper__.relationships["submitted_documents"]
    assert parent_rel.viewonly is False


def test_consent_owner_check_constraint_present_on_model():
    """DB-04: Consent model defines check_consent_has_owner preventing orphan rows."""
    names = {
        c.name for c in Consent.__table__.constraints if isinstance(c, CheckConstraint)
    }
    assert "check_consent_has_owner" in names


def test_database_engine_pool_configuration():
    """Verify SQLAlchemy pool settings are explicitly configured with pre-ping and recycle."""
    assert engine.pool._pre_ping is True
    assert engine.pool._recycle == settings.DB_POOL_RECYCLE
    assert settings.DB_POOL_SIZE >= 1
    assert settings.DB_MAX_OVERFLOW >= 0
    assert settings.DB_POOL_TIMEOUT >= 1
    assert settings.DB_POOL_RECYCLE >= 60
