# Completed Priority 3 CI Remediation — Historical PostgreSQL Migration Verification (`VERIFY-S02-04`)

**Task:** `PRIORITY_03_CI_REMEDIATION`  
**Starting Commit:** `3ee15b771481aee61fe140b8e7ce8ae4ea93b612`  
**Branch:** `inti-dev`  
**Original Failing CI Run:** `CREDORA Full-Stack CI` `52924364015` (`postgresql-16-integration` `163851799655`: `128 passed, 2 failed` on `VERIFY-S02-04`; other 6/7 jobs passed; `Backend Regression & Integrity CI` `52924364006` passed).

---

## 1. Root Cause & Changes

- **Root Cause:** `backend/tests/test_segment13_postgresql_verification.py:148` hardcoded `assert "b2c3d4e5f6a7" in res_cur.stdout` after `alembic upgrade head`, whereas the single Alembic head had legitimately advanced through Priority 2 (`c3d4e5f6a7b8`) and Priority 3 (`d4e5f6a7b8c9`).
- **Changes Made (`backend/tests/test_segment13_postgresql_verification.py`):**
  - Added `_get_single_alembic_head()` using `ScriptDirectory.from_config(Config(alembic.ini)).get_heads()` and asserted `expected_head == "d4e5f6a7b8c9"`.
  - Added `test_alembic_single_head_and_lineage_chain_through_priority3()` (offline regression test verifying single head `d4e5f6a7b8c9` and unbroken `walk_revisions()` across `e7f5b0c34d16`, `f1a2b3c4d5e6`, `a1b2c3d4e5f6`, `b2c3d4e5f6a7`, `c3d4e5f6a7b8`, `d4e5f6a7b8c9`).
  - Expanded `VERIFY-S02-04` post-upgrade table verification to assert `income_sources`, `income_events`, and `income_simulation_runs` alongside `document_requests`, `submitted_documents`, `student_profiles`, and `operational_alerts`.

---

## 2. Local Verification Results

- **Backend Migration, DB, P2, P3 & Student Suite:** `69 passed, 7 skipped` (`test_segment13_postgresql_verification.py`, `test_segment02_database.py`, `test_segment09_deployment.py`, `test_migrations.py`, `test_models.py`, `test_priority02_income_aggregation.py`, `test_priority03_income_simulation.py`, `test_student_workflow.py`, `test_segment04_student_engine.py`).
  - *Skipped locally:* 7 live PostgreSQL 16 / `python-multipart` tests (no local PG 16 server or `python-multipart` in local Py3.9).
- **Frontend ESLint, Typecheck & Build:** `PASS` (`eslint`: 0 errors / 0 warnings; `tsc --noEmit`: 0 errors; `next build`: 21/21 routes).
- **Frozen ML Artifact Hashes:** All 6 SHA256 hashes under `models/artifacts/` verified unchanged.
