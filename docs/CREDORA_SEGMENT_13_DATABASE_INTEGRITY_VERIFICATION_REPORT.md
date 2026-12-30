# CREDORA Segment 13 — PostgreSQL Migration Lineage, Concurrency & Restart Persistence Verification Report

**Project:** CREDORA (formerly PARAKH)  
**Repository:** `Guneshbari/PARAKH` (`origin`: `git@github.com:Guneshbari/PARAKH.git`)  
**Branch:** `inti-dev`  
**Baseline Commit:** `b0b0661a4deded7140d2703ea78d25de9b93238e`  
**Verification Commit:** `92bfef790ca415fbcbbae11b21d61bd119acfcde`  
**Verified CI Runs:**
- `CREDORA Full-Stack CI` Run [`52823245754`](https://github.com/Guneshbari/PARAKH/actions/runs/52823245754) — **7/7 jobs `success`**
- `Backend Regression & Integrity CI` Run [`52823245774`](https://github.com/Guneshbari/PARAKH/actions/runs/52823245774) — **`success`**

---

## 1. Scope & Verdict

**Verdict:** **`DATABASE VERIFICATION COMPLETE — VERIFY-S02-04, VERIFY-S02-05, AND VERIFY-S02-06 VERIFIED ON LIVE POSTGRESQL 16`**

All three remaining database verification items (`VERIFY-S02-04`, `VERIFY-S02-05`, `VERIFY-S02-06`) passed against live **PostgreSQL 16** in GitHub Actions without weakening constraints, skipping tests, or rewriting historical Alembic migrations.

---

## 2. Historical Migration Lineage (`VERIFY-S02-04`)

- **Test File:** [test_segment13_postgresql_verification.py](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/backend/tests/test_segment13_postgresql_verification.py)
- **Test Function:** `test_verify_s02_04_historical_migration_upgrade_from_predecessor` (parametrized across `e7f5b0c34d16` and `f1a2b3c4d5e6`)
- **CI Job:** `postgresql-16-integration` (`52823245754`) — **`success`**
- **Verified Behavior:**
  - Created isolated disposable PostgreSQL 16 databases (`credora_s13_e7f5b0c34d16_*` and `credora_s13_f1a2b3c4d5e6_*`) and dropped them in `finally:`.
  - Upgraded each database to its exact predecessor head (`e7f5b0c34d16` and `f1a2b3c4d5e6`), seeded representative `users`, `applicant_profiles` (matching the predecessor schema), `applications`, and `consents` rows, and ran `alembic -c alembic.ini upgrade head`.
  - Confirmed `alembic current` reached single head **`b2c3d4e5f6a7`**, all seeded records remained intact, all expected tables (`document_requests`, `submitted_documents`, `student_profiles`, `operational_alerts`) were present, and `check_consent_has_owner` rejected orphan consent inserts with `CheckViolation`.

---

## 3. PostgreSQL 16 Concurrency Verification (`VERIFY-S02-05`)

- **Test Functions:**
  - `test_verify_s02_05_concurrent_unique_email_and_consent_rollback`
  - `test_verify_s02_05_serialized_application_updates_and_reviews`
- **CI Job:** `postgresql-16-integration` (`52823245754`) — **`success`**
- **Isolation & Conflict Behavior:** PostgreSQL default `READ COMMITTED` paired with SQLAlchemy row-level locking (`SELECT ... FOR UPDATE`) and database unique/check constraints (`threading.Barrier(2)` synchronization, zero arbitrary sleeps):
  1. **Unique Email Race:** Two concurrent sessions racing to insert identical `users.email` yielded exactly `["COMMITTED", "INTEGRITY_ERROR"]` and 1 persisted `User` row.
  2. **Concurrent Consent + Rollback Isolation:** Concurrent valid `Consent` commit and orphan `Consent` `CheckViolation` rollback yielded `["COMMITTED", "ROLLED_BACK"]` with 1 persisted `Consent` row.
  3. **Serialized Application Updates:** Two concurrent sessions adding `1000.00` and `2500.00` to `requested_loan_amount = 20000.00` via `with_for_update()` produced `23500.00` with zero lost updates.
  4. **Serialized Review Submissions:** Two concurrent sessions submitting `ReviewOutcome` on the same `Application` via `with_for_update()` yielded `["CREATED", "SKIPPED_ALREADY_COMPLETED"]`, 1 persisted `ReviewOutcome`, and `ApplicationStatus.COMPLETED`.

---

## 4. Docker Compose Restart Persistence (`VERIFY-S02-06`)

- **CI Job:** `docker-production-smoke` (`52823245754`) — **`success`**
- **Verified Sequence:**
  1. Seeded Student and Gig Worker `User`, `ApplicantProfile`, `Application`, `Consent`, and `ReviewOutcome` records in the live Docker Compose PostgreSQL 16 container.
  2. Stopped and restarted `backend` (`docker compose stop backend && docker compose start backend`), verified `/ready` returned HTTP `200`.
  3. Stopped and restarted both `postgres` and `backend` on the same persistent volume (`postgres_data`), waited for `pg_isready` and `/ready` HTTP `200`.
  4. Verified all seeded records, foreign keys, and workflow states (`COMPLETED`, `UNDER_REVIEW`) survived with **zero duplicates**.

---

## 5. Protected Invariants

- Student deterministic policy `credora-student-deterministic v1.2.0` unchanged.
- All 6 frozen Gig Worker ML artifacts verified unchanged (`ml-regression-and-benchmarks` `success`).
- `ML-05` remains `OPEN` pending formal ML governance approval.
- `OPS-03` remains `PARTIALLY_REMEDIATED` pending external production backend verification.
