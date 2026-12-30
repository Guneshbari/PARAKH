# Segment 02 — Database, Migrations & Data Persistence Remediation Report

**Repository:** `Guneshbari/PARAKH` (CREDORA)  
**Branch:** `inti-dev`  
**Date:** 2026-12-30  
**References:**
- [CREDORA_END_TO_END_GAP_ANALYSIS.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/CREDORA_END_TO_END_GAP_ANALYSIS.md)
- [SEGMENT_01_SECURITY_REMEDIATION_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/SEGMENT_01_SECURITY_REMEDIATION_REPORT.md)

---

## 1. Executive Summary

Segment 02 restored broken SQLAlchemy model exports from the `7b10ef2` merge, unified the forked Alembic migration graph into a single linear head (`b2c3d4e5f6a7`), aligned ORM cascade/relationship semantics with PostgreSQL FK behavior, added a non-destructive `check_consent_has_owner` constraint, hardened SQLAlchemy connection pooling and FastAPI shutdown pool disposal, and fixed the dead insufficient-evidence alert check in `AssessmentService`.

Zero changes were made to the Student deterministic assessment engine, the Gig Worker ML pipeline, frozen model artifacts, or Segment 01 security hardening.

## 2. Original Gap Analysis Findings Addressed

| Finding ID | Severity | Status | Remediation Summary |
| :--- | :---: | :--- | :--- |
| **BE-01** | CRITICAL | **FIXED** | Restored `DocumentRequest`, `DocumentType`, `AllowedFileType`, `DocumentRequestStatus`, and `SubmittedDocument` imports and `__all__` entries in `backend/app/models/__init__.py`. |
| **DB-01** | CRITICAL | **FIXED** | Added Alembic merge revision `a1b2c3d4e5f6` uniting heads `e7f5b0c34d16` and `f1a2b3c4d5e6`, followed by `b2c3d4e5f6a7`. Single head verified via `ScriptDirectory.get_heads()`. |
| **DB-02** | MEDIUM | **FIXED** | Removed `cascade="all, delete-orphan"` on `Application.operational_alerts` and set `passive_deletes=True` to match DB `ON DELETE SET NULL`. |
| **DB-03** | LOW | **FIXED** | Pointed `SubmittedDocument.document_request` `back_populates` to writable `submitted_documents` instead of `viewonly=True` `submitted_document`. |
| **DB-04** | LOW | **FIXED** | Added `check_consent_has_owner` `CheckConstraint` to `Consent` model and migration `b2c3d4e5f6a7`. |
| **DB-05** | INFORMATIONAL | **NOT_MODIFIED** | Redundant unique index in historical migration `f1a2b3c4d5e6` preserved to avoid destructive migration history edits. |
| **BE-03** | MEDIUM | **PARTIALLY_FIXED** | Fixed dead `hasattr(result, "is_insufficient_evidence")` check in `backend/app/services/assessment.py` to read `result.explanation.get("is_insufficient_evidence")`. Retained `mvs[0]` fallback for backward compatibility with single-version fixtures. |

## 3. Additional Improvements

- **Connection Pooling (`backend/app/core/config.py`, `backend/app/core/database.py`):** Added configurable `DB_POOL_SIZE=10`, `DB_MAX_OVERFLOW=20`, `DB_POOL_TIMEOUT=30`, and `DB_POOL_RECYCLE=1800` alongside `pool_pre_ping=True`.
- **Clean Shutdown (`backend/app/main.py`):** Added FastAPI `lifespan` context manager calling `engine.dispose()` on application shutdown.
- **Alembic Autogenerate Completeness (`backend/alembic/env.py`):** Added imports for `ConsentPreference`, `OperationalAlert`, `StudentProfile`, `StudentFundingRecord`, `StudentExpenseRecord`, and `StudentLiquidityRecord`.

## 4. Database Migrations & Revision Identifiers

1. `a1b2c3d4e5f6_merge_document_and_student_heads.py` — `Revises: e7f5b0c34d16, f1a2b3c4d5e6` (non-destructive merge no-op).
2. `b2c3d4e5f6a7_add_consent_owner_check_constraint.py` — `Revises: a1b2c3d4e5f6` (adds `check_consent_has_owner` on `consents`: `application_id IS NOT NULL OR applicant_profile_id IS NOT NULL`).

*Single head:* `b2c3d4e5f6a7`.

## 5. Files Modified & Added

- `backend/app/models/__init__.py`
- `backend/app/models/application.py`
- `backend/app/models/submitted_document.py`
- `backend/app/models/consent.py`
- `backend/app/core/config.py`
- `backend/app/core/database.py`
- `backend/app/main.py`
- `backend/app/services/assessment.py`
- `backend/alembic/env.py`
- `backend/alembic/versions/a1b2c3d4e5f6_merge_document_and_student_heads.py` *(new)*
- `backend/alembic/versions/b2c3d4e5f6a7_add_consent_owner_check_constraint.py` *(new)*
- `backend/tests/test_segment02_database.py` *(new)*
- `docs/CREDORA_END_TO_END_GAP_ANALYSIS.md` *(updated with Section 23)*
- `docs/SEGMENT_02_DATABASE_REMEDIATION_REPORT.md` *(new)*

## 6. Test Execution Results

- **Exact command:**
  ```bash
  cd backend && python3 -m pytest tests/test_segment02_database.py tests/test_migrations.py tests/test_models.py tests/test_repositories.py tests/test_persistence.py tests/test_database.py tests/test_services.py tests/test_schemas.py tests/test_consent_privacy.py tests/test_student_workflow.py tests/test_segment01_security.py -v --tb=short
  ```
- **Result:** Exit code `0` — **`112 passed, 11 skipped, 14 warnings in 9.03s`**
  - Both previously failing `tests/test_migrations.py` tests (`test_initial_migration_script_registered`, `test_offline_sql_generation`) now **PASS**.
  - All 7 new tests in `tests/test_segment02_database.py` **PASS** (model exports, single Alembic head `b2c3d4e5f6a7`, offline DDL for all 17 domain tables + `check_consent_has_owner`, non-destructive `operational_alerts` relationship, writable `submitted_documents` `back_populates`, consent check constraint, pooling configuration).
  - **Skipped (environmental):** 5 live PostgreSQL integration tests (no running Postgres 16 instance in this sandbox) and 6 router tests in `test_segment01_security.py` (missing `python-multipart` in local Python 3.9).

## 7. Known Environmental Limitations

- **No live PostgreSQL 16 server in sandbox:** Live `alembic upgrade head`, live `alembic downgrade`, concurrent PostgreSQL write tests, and JSONB/restart persistence tests against PostgreSQL 16 could **not** be executed here. **SQLite was not used as a substitute claim for PostgreSQL correctness.** Run `python3 scripts/test_docker_integration.py` and `docker compose up -d` in an environment with Docker daemon + PostgreSQL 16 to complete live verification.

## 8. Acceptance Verdict

**Code & offline migration integrity: PASS.** Live PostgreSQL 16 upgrade/concurrency verification remains pending in a Docker/PostgreSQL environment before production release.
