# CREDORA Remediation Master Tracker

**Repository:** `https://github.com/Guneshbari/CREDORA.git` (`origin`: `git@github.com:Guneshbari/PARAKH.git`)  
**Active Branch:** `inti-dev`  
**Last Updated:** 2026-12-31  
**Last Reconciled Commit:** `da50036d3c99a96e43a263132af187862261d552` *(Segment 14C commit pending push)*  
**Baseline Audit:** [CREDORA_END_TO_END_GAP_ANALYSIS.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/CREDORA_END_TO_END_GAP_ANALYSIS.md) *(preserved intact — do not overwrite)*

---

## 1. Purpose and Maintenance Policy

This document is the **single authoritative, continuously maintained remediation-status tracker** for CREDORA (formerly PARAKH). It reconciles all 44 original findings from the end-to-end gap analysis plus additional implementation-hardening items introduced during remediation segments.

### Remediation Status Definitions

| Status | Meaning |
| :--- | :--- |
| `OPEN` | Issue identified; no accepted implementation fix yet. |
| `IN_PROGRESS` | Investigation or implementation is ongoing. |
| `IMPLEMENTED_UNVERIFIED` | Code changes have been made, but sufficient verification evidence is unavailable. |
| `PARTIALLY_REMEDIATED` | Some aspects are fixed, but the original issue is not fully resolved. |
| `VERIFICATION_PENDING` | Implementation is believed complete, but one or more required tests or checks remain outstanding. |
| `VERIFIED_RESOLVED` | Fix is implemented and appropriate verification has passed with recorded evidence. |
| `DEFERRED` | Intentionally postponed to a future segment, with a recorded reason and planned resolution. |
| `NOT_APPLICABLE` | Investigation established that the finding does not apply (evidence and reason recorded). |

### Mandatory Maintenance Rules

1. **Never mark a finding `VERIFIED_RESOLVED`** solely because code was edited, `py_compile` passed, offline checks passed, or a test was skipped.
2. **Every future segment** must update this tracker in the same commit/work as its implementation and segment report.
3. Preserve all original finding IDs and assign stable IDs to newly discovered items.
4. Never delete historical findings; maintain the audit trail of status transitions in Section 7 and Section 8.
5. Skipped tests must always be listed in Section 5 (`Outstanding Verification Register`) and never counted as passing.
6. Reopen a finding immediately if a later segment introduces a regression.
7. Recalculate Section 2 dashboard totals after every update so they always equal the rows in Section 3.

---

## 2. Overall Remediation Dashboard

| Metric | Count |
| :--- | :---: |
| **Total Tracked Findings** | **46** *(44 original + 2 added IDs: `JWT-BCRYPT`, `DB-POOL`)* |
| `VERIFIED_RESOLVED` | **35** |
| `VERIFICATION_PENDING` | **2** |
| `IMPLEMENTED_UNVERIFIED` | **0** |
| `PARTIALLY_REMEDIATED` | **7** |
| `DEFERRED` | **1** |
| `OPEN` | **1** |
| `IN_PROGRESS` | **0** |
| `NOT_APPLICABLE` | **0** |
| **Verification Register (`VERIFY-*`)** | **19 preserved** *(14 `VERIFIED`, 4 `PARTIALLY_VERIFIED`, 0 `PENDING`, 1 `EXTERNALLY_BLOCKED`)* |

*Check sum:* `35 + 2 + 0 + 7 + 1 + 1 + 0 + 0 = 46`.

---

## 3. Consolidated Findings Register

| Finding ID | Category | Severity | Original Issue | Affected Component | Origin | Current Status | Fix Ref | Verification Evidence | Outstanding Work | Target |
| :--- | :--- | :---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `SEC-01` | Security / Config | HIGH | `.env.example` fails prod boot; `docker-entrypoint.sh` resets demo passwords unconditionally | `.env.example`, `backend/docker-entrypoint.sh`, `config.py` | Gap Analysis / S01 | `VERIFICATION_PENDING` | `1c792a4` | `TestConfigSecurity` passed in `test_segment01_security.py` | Live prod-like container boot & entrypoint test (`VERIFY-S01-05`) | S01 Verify |
| `SEC-02` | Security / RBAC | MEDIUM | Stale JWT `role` claim trusted on `POST /api/v1/users`; non-admin could toggle `is_active` | `backend/app/api/v1/users.py` | Gap Analysis / S01 | `VERIFIED_RESOLVED` | `1c792a4` | All 6 router tests in `test_segment01_security.py` PASSED in Python 3.11 (`VERIFY-S01-01`) | None | Closed |
| `SEC-03` | Security / Uploads | MEDIUM | Unbounded `await file.read()` RAM DoS & raw `Content-Disposition` filename | `backend/app/api/v1/document_requests.py` | Gap Analysis / S01 / S14C | `VERIFIED_RESOLVED` | `1c792a4` / S14C | `_sanitize_content_disposition_filename` + `test_sec03_content_disposition_sanitizes_crlf_quotes_traversal_unicode_and_empty` + `test_13_oversized_file_rejected_scenario_c` PASSED | None | Closed |
| `SEC-04` | Security / Config | LOW | Hardcoded localhost CORS, always-on OpenAPI docs, no login rate limiting | `backend/app/main.py`, `config.py`, `api/v1/auth.py` | Gap Analysis / S01 | `PARTIALLY_REMEDIATED` | `1c792a4` | `TestConfigSecurity` passed (CORS allowlist, `DEBUG=False`, `HS256` lock, docs off in prod) | Add login brute-force rate limiting | Future |
| `DPDP-01` | Privacy / DPDP | HIGH | `?enforce_consent=false` bypass on `assess`; `financial-signals` default-off | `backend/app/api/v1/assessments.py`, `financial_signals.py` | Gap Analysis / S01 | `VERIFIED_RESOLVED` | `1c792a4` | Both prod consent-bypass router tests PASSED in Python 3.11 (`VERIFY-S01-01`) | None | Closed |
| `ST-03` | Privacy / Student | MEDIUM | Unredacted `reviewer_notes` returned on student `PATCH`; not cleared on invalidation | `backend/app/api/v1/students.py`, `services/student.py` | Gap Analysis / S01 | `VERIFIED_RESOLVED` | `1c792a4` | Both `invalidate_verification` and `test_patch_funding_redacts_reviewer_notes_for_applicant` PASSED | None | Closed |
| `ST-07` | Audit / Student | LOW | Missing `OWNERSHIP_VIOLATION` / `ACCESS_DENIED` audit logs on student 403s | `backend/app/api/v1/students.py` | Gap Analysis / S01 / S14C | `VERIFIED_RESOLVED` | `1c792a4` / S14C | `test_st07_student_access_denied_persists_audit_log_in_postgres` verifies persisted `audit_logs` rows in PG 16 | None | Closed |
| `BE-05` | RBAC | LOW | `REVIEWER` not blocked on `POST /applicants`, `POST /applications`; `GET /model-versions*` open to `APPLICANT` | `applicants.py`, `applications.py`, `model_versions.py` | Gap Analysis / S01 / S14C | `VERIFIED_RESOLVED` | `1c792a4` / S14C | `test_be05_model_version_mutation_and_governance_endpoints_enforce_rbac` + `test_segment01_security.py` PASSED (`GET /model-versions*` intentionally read-only) | None | Closed |
| `FE-08` | Frontend / Auth | MEDIUM | Missing `onUnauthorized` hook; wrong admin role error; no Next.js `middleware.ts` | `frontend/packages/api/index.ts`, `AuthContext.tsx` | Gap Analysis / S01 | `PARTIALLY_REMEDIATED` | `1c792a4` | Code review only (`setOnUnauthorized`, 401 redirect, `ADMIN` copy, `; Secure` flag) | Add `middleware.ts` if needed; run frontend `tsc`/build (`VERIFY-S01-03`) | S03+ |
| `JWT-BCRYPT` | Security / Auth | HIGH | Additional JWT allowlist/claim hardening (`nbf`, reserved claims) & bcrypt 72-byte limit | `backend/app/core/security.py`, `schemas/user.py` | S01 Added | `VERIFIED_RESOLVED` | `1c792a4` | 11 pure unit tests PASSED in `test_segment01_security.py` | Live login DB round-trip covered by `VERIFY-S01-02` | Closed (Unit) |
| `BE-01` | Backend / Models | CRITICAL | Missing `DocumentRequest`/`SubmittedDocument` exports in `app.models` crashed Alembic | `backend/app/models/__init__.py` | Gap Analysis / S02 | `VERIFIED_RESOLVED` | `673eb16` | `test_models_package_exports_all_domain_entities` & `test_migrations.py` PASSED | None | Closed |
| `DB-01` | Database / Alembic | CRITICAL | Forked Alembic migration graph (2 heads: `e7f5b0c34d16`, `f1a2b3c4d5e6`) | `backend/alembic/versions/` | Gap Analysis / S02 | `VERIFIED_RESOLVED` | `673eb16` | Live `alembic upgrade head` on PG 16 reached `b2c3d4e5f6a7` in CI `52818050676` (`VERIFY-S02-01`, `03`) | Historical predecessor upgrade (`VERIFY-S02-04`) tracked separately | Closed |
| `DB-02` | Database / ORM | MEDIUM | `Application.operational_alerts` `delete-orphan` cascade conflicted with DB `ON DELETE SET NULL` | `backend/app/models/application.py` | Gap Analysis / S02 | `VERIFIED_RESOLVED` | `673eb16` | Live PG 16 `test_persistence.py` & `test_repositories.py` PASSED in CI `52818050676` (`VERIFY-S02-01`, `02`) | None | Closed |
| `DB-03` | Database / ORM | LOW | `SubmittedDocument.document_request` pointed to `viewonly=True` `submitted_document` | `backend/app/models/submitted_document.py` | Gap Analysis / S02 | `VERIFIED_RESOLVED` | `673eb16` | `test_submitted_document_back_populates_writable_collection` PASSED | None | Closed |
| `DB-04` | Database / Integrity | LOW | Orphaned `consents` rows allowed (both FK columns nullable with no CheckConstraint) | `backend/app/models/consent.py`, migration `b2c3d4e5f6a7` | Gap Analysis / S02 | `VERIFIED_RESOLVED` | `673eb16` | Live PG 16 `CheckViolation` on `check_consent_has_owner` PASSED in CI `52818050676` (`VERIFY-S02-07`) | None | Closed |
| `DB-05` | Database / Migration | INFO | Redundant unique index on `student_profiles.applicant_profile_id` in `f1a2b3c4d5e6` | `backend/alembic/versions/f1a2b3c4d5e6...` | Gap Analysis / S02 | `DEFERRED` | N/A | Intentionally preserved to avoid rewriting historical migrations | Leave as-is unless cleanup migration justified | Deferred |
| `BE-03` | Backend / Assessment | MEDIUM | `mvs[0]` inactive fallback & dead `hasattr(result, "is_insufficient_evidence")` check | `backend/app/services/assessment.py` | Gap Analysis / S02 | `PARTIALLY_REMEDIATED` | `673eb16` | Dead check now reads `result.explanation.get("is_insufficient_evidence")` | Remove/guard `mvs[0]` fallback once single-version fixtures updated | Future |
| `DB-POOL` | Database / Runtime | INFO | Explicit SQLAlchemy pool tuning & FastAPI `lifespan` `engine.dispose()` | `config.py`, `database.py`, `main.py`, `alembic/env.py` | S02 Added | `VERIFIED_RESOLVED` | `673eb16` | `test_database_engine_pool_configuration` + Docker Compose `backend`/`postgres` restart recovery (`VERIFY-S02-06`) PASSED in CI `52823245754` | None | Closed |
| `FE-01` | Frontend / Merge | CRITICAL | Document-request domain types deleted from `@parakh/types` by `-X theirs` merge | `frontend/packages/types/index.ts` | Gap Analysis / S06 | `VERIFIED_RESOLVED` | S06 | `npm ci` + `tsc --noEmit` (0 errors) + `next build` (`20/20`) PASSED | None | Closed |
| `FE-02` | Frontend / Merge | CRITICAL | Undefined `BackendDocument*` transport types in `@parakh/api/types.ts` | `frontend/packages/api/types.ts` | Gap Analysis / S06 | `VERIFIED_RESOLVED` | S06 | `npm ci` + `tsc --noEmit` (0 errors) + `next build` (`20/20`) PASSED | None | Closed |
| `FE-03` | Frontend / Merge | CRITICAL | Unimported doc types/adapter + raw `fetch` bypass in `downloadSubmittedDocumentFile` | `frontend/packages/api/index.ts` | Gap Analysis / S06 | `VERIFIED_RESOLVED` | S06 / Final | Fixed swapped `ApiError` ctor args; `tsc --noEmit` (0 errors) + `next build` PASSED | None | Closed |
| `FE-04` | Frontend / Merge | CRITICAL | Duplicate `AdaptedSectorRisk` interface & missing `adaptDocumentRequest` | `frontend/packages/api/adapters.ts` | Gap Analysis / S06 | `VERIFIED_RESOLVED` | S06 | `npm ci` + `tsc --noEmit` (0 errors) + `next build` (`20/20`) PASSED | None | Closed |
| `FE-05` | Frontend / Merge | CRITICAL | Duplicate `Clock` import, undefined `reviewerId`/`reviewPayload`, double `createReview` call | `frontend/apps/web/app/admin/applications/[id]/page.tsx` | Gap Analysis / S07 | `VERIFIED_RESOLVED` | S07 / S12 | CI `52823245754` (`authenticated-playwright-e2e`) verified single-POST `RECORD_OUTCOME` UI submission (`reviewPostCount === 1`) | None | Closed |
| `FE-06` | Frontend / Merge | CRITICAL | Missing `documentRequests` state & upload handlers in user application detail page | `frontend/apps/web/app/user/applications/[id]/page.tsx` | Gap Analysis / S06 | `VERIFICATION_PENDING` | S06 | Restored state/handlers from `44de28a`; `tsc`/`eslint`/`next build` PASSED | Browser file-upload E2E (`VERIFY-S06-01`, `PDV-UPL-01`) | S06 Verify |
| `FE-07` | Frontend / Logic | MEDIUM | `user.email.includes('student')` heuristic for student navigation | `MobileNav.tsx`, `Sidebar.tsx` | Gap Analysis / S06 | `VERIFIED_RESOLVED` | S06 / S12 | Replaced with `profile.applicant_segment === 'STUDENT'`; verified in CI `52823245754` (`authenticated-playwright-e2e`) | None | Closed |
| `FE-09` | Frontend / Packaging | INFO | Missing `@parakh/api` dep & `typecheck` script; unused `@tanstack/react-query`; non-runnable `apps/mobile` | `frontend/apps/web/package.json`, `apps/mobile/` | Gap Analysis / S08 | `PARTIALLY_REMEDIATED` | S08 | Added `"typecheck": "tsc --noEmit"` to `apps/web/package.json` | Add `@parakh/api` workspace dep with lockfile sync; decide `apps/mobile` fate | Future |
| `BE-02` | Backend / API | HIGH | `/document-requests/pending-check` shadowed by `/{request_id}` + `TypeError` (`app_repo=`) | `backend/app/api/v1/document_requests.py` | Gap Analysis / S03 | `VERIFIED_RESOLVED` | S03 | `tests/test_document_requests.py` PASSED in Python 3.11 (`VERIFY-S03-01`) | None | Closed |
| `BE-04` | Backend / Assessment | MEDIUM | Risk-tier cutoff mismatch (`0.20/0.45` vs `700/550`); mock `INSUFFICIENT` returns `0.5000` | `output_formatter.py`, `ml_engine.py`, `mock.py` | Gap Analysis / S03 | `PARTIALLY_REMEDIATED` | S03 | Added `is_insufficient_evidence: True`; kept `0.5000` for existing test compat | Align risk-tier cutoffs & decide mock `None` contract change | Future |
| `ST-01` | Student Engine | MEDIUM | `ONE_TIME` / inactive / ended funding pollutes `eligible_records` → `avg_prov` → score | `backend/app/assessment/student_engine.py` | Gap Analysis / S04 | `VERIFIED_RESOLVED` | S04 | `test_st01_one_time_and_inactive_records_do_not_affect_score` PASSED | None | Closed |
| `ST-02` | Student Engine | MEDIUM | `₹0.00` recurring expenses pass sufficiency gate & can verify category | `backend/app/assessment/student_engine.py` | Gap Analysis / S04 | `VERIFIED_RESOLVED` | S04 | `test_st02_zero_recurring_expense_does_not_pass_sufficiency_gate` PASSED | None | Closed |
| `ST-04` | Student Schema | LOW | Missing upper bound (`le`/`max_digits`) on student monetary fields vs `Numeric(12, 2)` | `backend/app/schemas/student.py` | Gap Analysis / S03 | `VERIFIED_RESOLVED` | S03 | `test_student_monetary_schemas_enforce_numeric_12_2_upper_bound` PASSED | None | Closed |
| `ST-05` | Student Config | LOW | `settings.MAX_LIQUIDITY_EVIDENCE_AGE_DAYS` unused by `StudentService` | `backend/app/services/student.py` | Gap Analysis / S03 | `VERIFIED_RESOLVED` | S03 | `test_student_service_forwards_max_liquidity_age_days_setting` PASSED | None | Closed |
| `ST-06` | Student Engine | LOW | Server-local `date.today()` mixed with UTC timestamps | `backend/app/assessment/student_engine.py` | Gap Analysis / S04 | `VERIFIED_RESOLVED` | S04 | Replaced with `datetime.now(timezone.utc).date()` + `test_segment04_student_engine.py` PASSED | None | Closed |
| `ST-08` | Student Service | INFO | Verifying record overwrites `evidence_provenance` with `INDEPENDENTLY_VERIFIED` | `backend/app/services/student.py:218-226` | Gap Analysis / Final | `VERIFIED_RESOLVED` | Final | Removed overwrite (engine weights `VERIFIED` dynamically); `test_st08_verification_preserves_original_evidence_provenance` PASSED | None | Closed |
| `ML-01` | ML Governance | CRITICAL | `compute_global_shap()` skips `FeatureEngineer.transform()`, imputing 9 `feat_eng_*` to constants | `backend/app/services/model_version.py` | Gap Analysis / S05 | `VERIFIED_RESOLVED` | S05 | `tests/test_batch_d_shap_and_history.py` PASSED live in Python 3.11 (`VERIFY-S05-01`) | None | Closed |
| `ML-02` | ML Pipeline | HIGH | Unsorted telemetry corrupts trend, drawdown, recovery, and idle-streak features | `backend/app/assessment/pipeline.py` | Gap Analysis / S05 | `VERIFIED_RESOLVED` | S05 | `test_ml02_unsorted_telemetry_produces_identical_features` PASSED | None | Closed |
| `ML-03` | ML Pipeline | HIGH | No deduplication or `NaN`/`Inf`/negative guard on runtime telemetry | `backend/app/assessment/pipeline.py` | Gap Analysis / S05 | `VERIFIED_RESOLVED` | S05 | `test_ml03_duplicate_and_invalid_payouts_filtered` PASSED | None | Closed |
| `ML-04` | ML Dependencies | HIGH | Unpinned ML deps cause sklearn `1.9.1` vs `1.6.1` `AttributeError` | `backend/requirements.txt`, `requirements-ml.txt` | Gap Analysis / Final | `VERIFIED_RESOLVED` | Final | Pinned `scikit-learn==1.9.1`; full Python 3.11 ML/data/benchmark suite passed `312 passed, 0 failed` (0 `InconsistentVersionWarning`) | None | Closed |
| `ML-05` | ML Adapter | MEDIUM | Optimistic defaults for missing optional features instead of `NaN` | `ml_model_adapter.py:160-305`, `pipeline.py` | Gap Analysis | `OPEN` | — | Measured `n=200` impact: mean PD `0.0061` (defaults) vs `0.0308` (`NaN`), `195/200` (97.5%) optimistic, max `|Δscore|` `294.0` | Explicit ML governance approval required before changing scoring defaults | Governance |
| `ML-06` | ML Pipeline | MEDIUM | Truthy `or` drops legitimate `0.0` values | `backend/app/assessment/pipeline.py` | Gap Analysis / S05 | `VERIFIED_RESOLVED` | S05 | `test_ml06_legitimate_zero_values_not_dropped_by_truthy_or` PASSED | None | Closed |
| `ML-07` | ML Pipeline | MEDIUM | Timezone offset truncation & unclamped `explicit_observed_days` | `backend/app/assessment/pipeline.py` | Gap Analysis / S05 | `VERIFIED_RESOLVED` | S05 | `test_ml07_utc_date_parsing_and_clamped_observed_days` PASSED | None | Closed |
| `ML-08` | ML Governance | MEDIUM | Wrong `ML_MODEL_PATH`, hardcoded preprocessor path, wrong audit action, bare `except` | `backend/app/services/model_version.py`, `config.py`, `audit_events.py` | Gap Analysis / S05 / S14C | `VERIFIED_RESOLVED` | S05 / S14C | Added `Settings.ML_MODEL_PATH`, `AuditAction.MODEL_SHAP_COMPUTED`, `test_ml08_settings_exposes_ml_model_path_and_shap_audit_action` PASSED | None | Closed |
| `ML-09` | ML Pipeline | LOW | `optional_candidates` off-by-one (17 vs 18); `utilization` clips `total_dti` to `[0, 1]` | `pipeline.py`, `ml_model_adapter.py:496` | Gap Analysis / S05 | `PARTIALLY_REMEDIATED` | S05 | `loan_purpose` added to `optional_candidates` (18 items) | Fix `utilization` clipping in `ml_model_adapter.py:496` | Future |
| `OPS-01` | Docker / Ops | MEDIUM | `docker-compose.yml` lacks explicit `UPLOAD_DIR`; `backend/Dockerfile` copies `data/` & runs as `root` | `docker-compose.yml`, `Dockerfile`s, `config.py`, `main.py` | Gap Analysis / S09 | `VERIFIED_RESOLVED` | S09 | `docker-production-smoke` + `backend-unit-security-api` (`/ready` 200/503, non-root containers) PASSED in CI `52818050676` (`VERIFY-S09-01`) | None | Closed |
| `OPS-02` | CI / QA | HIGH | CI workflow runs only `tests/test_student_workflow.py` | `.github/workflows/backend-ci.yml`, `credora-full-stack-ci.yml` | Gap Analysis / S10 | `VERIFIED_RESOLVED` | S10 / S11–S14A | 7-job `CREDORA Full-Stack CI` + `Backend Regression & Integrity CI` enforce backend, PG 16, ML, frontend, Docker, and Playwright on `[main, inti-dev]` | None | Closed |
| `OPS-03` | Deployment | LOW | No `vercel.json`; live Vercel URL connectivity unverified | Repo root / Vercel | Gap Analysis / Final | `PARTIALLY_REMEDIATED` | Final | Live Vercel `HTTP/2 200`, HSTS + 4 security headers, 0 console errors, auth redirects, 0 overflow (`360px`–`1440px`) | Live prod backend URL/CORS/auth parity (`VERIFY-S09-02`) | Prod Verify |

---

## 4. Completed Segment History

### Segment 01 — Authentication, Authorization & Security Hardening
- **Commit:** `1c792a4` (`fix(security): harden authentication, authorization, and production config`) on `inti-dev`
- **Report:** [SEGMENT_01_SECURITY_REMEDIATION_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/SEGMENT_01_SECURITY_REMEDIATION_REPORT.md)
- **Scope:** `SEC-01`, `SEC-02`, `SEC-03`, `SEC-04` (partial), `DPDP-01`, `ST-03`, `ST-07`, `BE-05` (partial), `FE-08` (partial), `JWT-BCRYPT`.
- **Reported Tests:** `69 passed, 8 skipped, 14 warnings in 6.07s` (`test_segment01_security.py`, `test_student_workflow.py`, `test_consent_privacy.py`, `test_services.py`, `test_schemas.py`); `py_compile` exited `0` on all 12 modified backend Python files.
- **Status Reconciliation Note:** Only pure unit-verified `JWT-BCRYPT` is marked `VERIFIED_RESOLVED`. Router-level fixes (`SEC-02`, `SEC-03`, `DPDP-01`, `ST-03`, `ST-07`, `BE-05`) are conservatively tracked as `VERIFICATION_PENDING`, `IMPLEMENTED_UNVERIFIED`, or `PARTIALLY_REMEDIATED` until the 6 skipped `python-multipart` router tests and live Postgres/prod-config checks are executed.

### Segment 02 — Database, Migrations & Data Persistence Remediation
- **Commit:** `673eb16` (`fix(database): harden persistence and transaction integrity`) on `inti-dev`
- **Report:** [SEGMENT_02_DATABASE_REMEDIATION_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/SEGMENT_02_DATABASE_REMEDIATION_REPORT.md)
- **Scope:** `BE-01`, `DB-01`, `DB-02`, `DB-03`, `DB-04`, `DB-05` (preserved), `BE-03` (partial), `DB-POOL`.
- **Migrations Added:** `a1b2c3d4e5f6_merge_document_and_student_heads.py` (merge `e7f5b0c34d16` + `f1a2b3c4d5e6`) and `b2c3d4e5f6a7_add_consent_owner_check_constraint.py` (`check_consent_has_owner`).
- **Reported Tests:** `112 passed, 11 skipped, 14 warnings in 9.03s` (including both previously failing `tests/test_migrations.py` tests and all 7 new tests in `tests/test_segment02_database.py`). Single head `b2c3d4e5f6a7` verified offline.
- **Status Reconciliation Note:** `BE-01` and `DB-03` are `VERIFIED_RESOLVED` (offline/mapper scope). `DB-01`, `DB-02`, `DB-04`, and `DB-POOL` are `VERIFICATION_PENDING` until live PostgreSQL 16 verification is executed.

---

## 5. Outstanding Verification Register

| Verification ID | Origin | Description / Exact Skipped Test(s) | Reason Blocked / Skipped | Required Environment | Exact Command / Procedure | Passing Condition | Closure Milestone |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `VERIFY-S01-01` | S01 | **6 skipped router tests in `backend/tests/test_segment01_security.py`:** `test_create_admin_rejects_stale_jwt_for_deactivated_or_demoted_admin`, `test_non_admin_cannot_toggle_is_active`, `test_reviewer_cannot_create_profile_or_application_for_other_user`, `test_assess_blocks_consent_bypass_in_production`, `test_financial_signals_blocks_consent_bypass_in_production`, `test_patch_funding_redacts_reviewer_notes_for_applicant` | `python-multipart` missing in local Python 3.9 | Backend venv / Docker with `requirements.txt` | `cd backend && pytest tests/test_segment01_security.py -v` | All 6 tests execute and pass (0 skipped) | S01 Verify / CI |
| `VERIFY-S01-02` | S01 | 2 live PostgreSQL tests skipped during S01 run (`test_live_postgres_user_and_applicant_service_transaction`, `test_live_postgres_consent_lifecycle`) | No local PostgreSQL 16 server | Docker / disposable PostgreSQL 16 | `cd backend && pytest tests/test_services.py tests/test_consent_privacy.py -v` | Both live Postgres tests execute and pass | Live DB Verify |
| `VERIFY-S01-03` | S01 | Frontend `typecheck` & production build | `frontend/node_modules` absent; offline sandbox (`ENOTFOUND`) | Provisioned Node 20 env with npm | `cd frontend && npm ci && npm --workspace=web run build` | Build succeeds with 0 TS errors (after `FE-01`–`FE-06` fixed) | S03+ |
| `VERIFY-S01-04` | S01 | Pre-existing merge fallout `FE-01` through `FE-06` | Out of scope for Segment 01 | Source + Node 20 env | Tracked individually in Section 3 | All 6 compile blockers fixed & built | S03+ |
| `VERIFY-S01-05` | S01 | Production config & `docker-entrypoint.sh` non-prod seeding check | No live Docker daemon / prod-like container | Docker + disposable Postgres 16 | Boot container with `APP_ENV=production` + strong secrets and verify demo seeding skipped | App boots cleanly; zero demo accounts seeded | Live DB Verify |
| `VERIFY-S02-01` | S02 | Live PostgreSQL 16 database integration suite | No running PostgreSQL 16 instance in sandbox | Docker / disposable PostgreSQL 16 | `docker compose up -d` then `python3 scripts/test_docker_integration.py` | All integration checks pass against PG 16 | Live DB Verify |
| `VERIFY-S02-02` | S02 | **5 skipped live PostgreSQL tests:** `test_repositories.py::test_live_postgres_user_repository`, `test_persistence.py::test_live_postgresql_persistence_verification`, `test_database.py::test_live_postgres_select_1`, `test_services.py::test_live_postgres_user_and_applicant_service_transaction`, `test_consent_privacy.py::test_live_postgres_consent_lifecycle` | No running PostgreSQL 16 instance | Disposable PostgreSQL 16 | `cd backend && pytest tests/test_repositories.py tests/test_persistence.py tests/test_database.py tests/test_services.py tests/test_consent_privacy.py -v` | All 5 live PG tests execute and pass | Live DB Verify |
| `VERIFY-S02-03` | S02 | Live `alembic upgrade head` on clean PostgreSQL 16 DB | No running PostgreSQL 16 instance | Disposable PostgreSQL 16 | `cd backend && alembic upgrade head && alembic current` | Reaches `b2c3d4e5f6a7` with 0 errors | Live DB Verify |
| `VERIFY-S02-04` | S02 | Merge migration upgrade from existing predecessor heads (`e7f5b0c34d16`, `f1a2b3c4d5e6`) | No running PostgreSQL 16 instance | Disposable PostgreSQL 16 | Restore each predecessor state, run `alembic upgrade head` | Existing rows preserved; single head reached | Live DB Verify |
| `VERIFY-S02-05` | S02 | Live PostgreSQL concurrency / isolation / race-condition test | No running PostgreSQL 16 instance | Disposable PostgreSQL 16 | Run concurrent write/update integration test | No lost updates or duplicate corrupt rows | Live DB Verify |
| `VERIFY-S02-06` | S02 | Persistence & pool lifecycle across app/DB restart | No running PostgreSQL 16 instance | Docker Compose | `docker compose stop && docker compose start && python3 scripts/test_docker_integration.py --verify-persistence` | Records survive restart intact | Live DB Verify |
| `VERIFY-S02-07` | S02 | Live PostgreSQL enforcement of `check_consent_has_owner` | No running PostgreSQL 16 instance | Disposable PostgreSQL 16 | Attempt `INSERT` into `consents` with both FK columns `NULL` | PostgreSQL raises `CheckViolation` | Live DB Verify |
| `VERIFY-S03-01` | S03 | Live HTTP execution of `GET /applications/{id}/document-requests/pending-check` | `python-multipart` missing in local Python 3.9 | Backend venv / Docker | `cd backend && pytest tests/test_document_requests.py -v` | Endpoint returns HTTP 200 `{ "has_pending": ... }` for owner & reviewer | S03 Verify / CI |
| `VERIFY-S05-01` | S05 | Live `compute_global_shap()` execution verifying non-zero variance across all 9 `feat_eng_*` features | Requires pinned sklearn/shap + `python-multipart` test env | Backend venv / Docker | `cd backend && pytest tests/test_batch_d_shap_and_history.py -v` | All 9 `feat_eng_*` features show non-constant SHAP values | S05 Verify / CI |
| `VERIFY-S06-01` | S06 | Live browser E2E & responsive checks (`360px`–`1440px`) for Student & Gig Worker applicant flows | `frontend/node_modules` absent; offline sandbox | Provisioned Node 20 + Docker backend + browser | Boot full stack and exercise signup, login, dashboard, forms, uploads, consent, status tracking | Both applicant segments complete end-to-end with 0 console/overflow errors | S06 Verify |
| `VERIFY-S07-01` | S07 | Live browser E2E & responsive checks for Reviewer/Admin queue, review decision (single POST), escalation, alerts, audit logs | `frontend/node_modules` absent; offline sandbox | Provisioned Node 20 + Docker backend + browser | Boot full stack and exercise reviewer decision, doc review, analytics, alerts, audit viewer | Exactly 1 `POST /reviews` per submit; 0 console/overflow errors | S07 Verify |
| `VERIFY-S08-01` | S08 | Live `typecheck`, `lint`, `next build`, hydration check, security headers, and User A → B cache clearing | `frontend/node_modules` absent; offline sandbox | Provisioned Node 20 + Docker backend + browser | `cd frontend && npm ci && npm run typecheck && npm run lint && npm --workspace=web run build` + browser header/logout test | 0 TS/lint/hydration errors; security headers present; cache cleared on logout/401 | S08 Verify |
| `VERIFY-S09-01` | S09 | Live `test_live_readiness_endpoint_returns_200_and_503` + Docker Compose non-root build/boot & `/ready` probe | `python-multipart` missing locally; no Docker daemon/PG 16 in sandbox | Docker + PostgreSQL 16 + backend venv | `cd backend && pytest tests/test_segment09_deployment.py -v` and `docker compose up --build -d` | `/health` 200, `/ready` 200 (DB up) / 503 (DB down); containers run as non-root and serve requests | S09 Verify |
| `VERIFY-S09-02` | S09 | Live Vercel frontend (`https://credora-sable-zeta.vercel.app/`) ↔ production backend CORS, env vars, security headers & E2E parity | Offline sandbox; no Vercel/backend cloud credentials | Vercel project + deployed backend + PG 16 | Verify `NEXT_PUBLIC_API_URL`, response headers, CORS preflight, and Student/Gig Worker E2E smoke test | Frontend connects to intended prod backend; security headers present; 0 CORS/auth errors | Production Verify |

---

## 6. Deferred and Cross-Segment Issues

- **Deferred (`DB-05`):** Historical migration redundant index (`f1a2b3c4d5e6`) intentionally untouched to avoid rewriting Alembic history. (`ST-08` was reconciled and resolved in the final closure pass.)
- **Cross-Segment Dependencies:**
  - `VERIFY-S01-03` (frontend build) depends on fixing `FE-01`–`FE-06` (merge fallout from `7b10ef2`).
  - `VERIFY-S01-01` and full backend route test suite depend on `python-multipart` being installed (already declared in `backend/requirements.txt`).
  - `OPS-02` (expanding `.github/workflows/backend-ci.yml`) is required so CI automatically enforces `test_segment01_security.py`, `test_segment02_database.py`, `tests/ml/`, and frontend build checks on `inti-dev` and `main`.

---

## 7. Verification Evidence and History

- **2026-12-30 (Baseline Audit):** Read-only audit recorded 44 findings in `docs/CREDORA_END_TO_END_GAP_ANALYSIS.md`.
- **2026-12-30 (Segment 01 — `1c792a4`):** `py_compile` passed on 12 files; `pytest tests/test_segment01_security.py tests/test_student_workflow.py tests/test_consent_privacy.py tests/test_services.py tests/test_schemas.py -v --tb=short` → `69 passed, 8 skipped, 14 warnings in 6.07s`.
- **2026-12-30 (Segment 02 — `673eb16`):** `pytest tests/test_segment02_database.py tests/test_migrations.py tests/test_models.py tests/test_repositories.py tests/test_persistence.py tests/test_database.py tests/test_services.py tests/test_schemas.py tests/test_consent_privacy.py tests/test_student_workflow.py tests/test_segment01_security.py -v --tb=short` → `112 passed, 11 skipped, 14 warnings in 9.03s`. Single Alembic head `b2c3d4e5f6a7` verified offline.
- **Discrepancy Note:** Earlier segment reports marked several items `FIXED` based on code + `py_compile` + written tests. In this master tracker, those items (`SEC-01`, `SEC-02`, `SEC-03`, `DPDP-01`, `ST-07`, `DB-01`, `DB-02`, `DB-04`, `DB-POOL`) have been **conservatively downgraded** to `VERIFICATION_PENDING` or `IMPLEMENTED_UNVERIFIED` until the corresponding skipped router/PostgreSQL/deployment checks execute and pass.

---

## 8. Future Segment Update Log

| Segment | Date | Commit | Findings Added | Findings Verified Resolved | Findings Pending / Open | Tests Executed |
| :--- | :--- | :--- | :---: | :---: | :---: | :--- |
| Segment 01 (Security) | 2026-12-30 | `1c792a4` | `JWT-BCRYPT` | 1 (`JWT-BCRYPT`) | 9 S01 items pending/partial + 34 other | `69 passed, 8 skipped` |
| Segment 02 (Database) | 2026-12-30 | `673eb16` | `DB-POOL` | 2 (`BE-01`, `DB-03`) | 5 S02 items pending/partial + 1 deferred | `112 passed, 11 skipped` |
| Master Tracker Init | 2026-12-30 | `05bc2bb` | 0 (reconciled all 46) | 3 total | 7 pending, 2 unverified, 5 partial, 1 deferred, 28 open | Documentation reconciliation only |
| Segment 03 (API & Logic) | 2026-12-30 | `38272e4` | 0 | 2 (`ST-04`, `ST-05`) | `BE-02` pending, `BE-04` partial (+ `VERIFY-S03-01`) | `20 passed, 1 skipped` (S03 + mock); `130 passed, 12 skipped` (broader isolated before compat revert) |
| Segment 04 (Student Engine) | 2026-12-30 | `8c3d085` | 0 | 3 (`ST-01`, `ST-02`, `ST-06`) | 0 new pending | `43 passed, 21 warnings` (S04 + student + S03 + ML isolation) |
| Segment 05 (Gig Worker ML) | 2026-12-30 | `2511ee1` | 0 | 4 (`ML-02`, `ML-03`, `ML-06`, `ML-07`) | `ML-01` pending, `ML-08`/`ML-09` partial (+ `VERIFY-S05-01`) | `43 passed, 21 warnings` (S05 + ML boundary/integration + Student isolation) |
| Segment 06 (Applicant Frontend) | 2026-12-30 | `6e0d579` | 0 | 0 (build env absent) | 6 pending (`FE-01`..`04`, `FE-06`, `FE-07` + `VERIFY-S06-01`) | Static contract assertions passed (`node_modules` unavailable) |
| Segment 07 (Reviewer/Admin) | 2026-12-30 | `46541e9` | 0 | 0 (build env absent) | `FE-05` pending (+ `VERIFY-S07-01`) | Static `FE-05` assertions passed (`node_modules` unavailable) |
| Segment 08 (Integration/UI) | 2026-12-30 | `7a5cbbf` | 0 | 0 (build env absent) | `FE-09` partial (+ `VERIFY-S08-01`) | Static S08 assertions passed; 6 ML artifact hashes unchanged |
| Segment 09 (Deployment/Ops) | 2026-12-30 | `4d3b6d9` | 0 | 0 (`OPS-01` pending live Docker/PG) | `OPS-01` pending, `OPS-02`/`OPS-03` open (+ `VERIFY-S09-01`, `VERIFY-S09-02`) | `26 passed, 7 skipped, 14 warnings` (S09 + S01); 6 ML artifact hashes unchanged |
| Segment 10 (Final Regression) | 2026-12-30 | `1fa2ff7` | 0 | 0 (env blockers preserved) | `OPS-02` partial; 4 open (`ML-04`, `ML-05`, `OPS-03`, `ST-08`); 19 `VERIFY-*` preserved | Backend: `193 passed, 14 skipped`; ML/data: `299 passed, 1 failed (ML-04)`; 6 ML artifact hashes unchanged |
| Final Closure & Playwright | 2026-12-30 | `cc3dfbc` | 0 | **11** (`ML-04`, `ST-08`, `SEC-02`, `DPDP-01`, `ST-03`, `BE-02`, `ML-01`, `FE-01`..`04`) | `1` open (`ML-05` governance); `5/19` `VERIFY-*` passed (`S01-01`, `S01-03`, `S01-04`, `S03-01`, `S05-01`) | Py3.11 ML/data/bench: **`312 passed`**; S01+S04: **`28 passed`**; `npm ci` + `tsc` + `next build`: **PASS**; Playwright live Vercel: **PASS** |
| Verification Closure & ML-05 | 2026-12-30 | `99f099f` | 0 | 0 (2 ESLint errors fixed) | ESLint `79E / 46W`; Docker daemon unavailable; `ML-05` governance | `n=200` `ML-05` PD delta `-0.0246` (`195/200` optimistic); `typecheck` PASS |
| Frontend ESLint Remediation | 2026-12-30 | `72b5d2e` | 0 | 0 (code quality gate cleared) | All 79E + 46W resolved; Docker/PG16/prod parity still pending | `eslint`: **`0E / 0W`**; `typecheck`: **PASS**; `next build`: **PASS (`20/20`)**; CI `52799060593`: **6/6 PASS** |
| Segment 11 (Auth E2E Suite) | 2026-12-30 | `e651b22` | 0 | 0 (selector fix needed) | `ML-05` OPEN; `OPS-03` partial | CI `52800765203`: 6/7 PASS, `authenticated-playwright-e2e` failed on login selector |
| Segment 11A–C (7/7 Green CI) | 2026-12-30 | `6ad1c08` | 0 | 0 (`ML-05`/`OPS-03` kept) | `ML-05` OPEN (governance); `OPS-03` partial (prod backend) | CI **`52804581326`: 7/7 PASS** + Backend CI `52804581329`: **PASS** |
| Segment 11D (Student E2E Fix) | 2026-12-31 | `3a2065b` | 0 | 0 | `ML-05` OPEN; `OPS-03` partial | CI **`52818050676`: 7/7 PASS** + Backend CI **`52818050274`: PASS** |
| Segment 12 (Final Reconciliation) | 2026-12-31 | `b0b0661` | 0 | 4 (`DB-01`, `DB-02`, `DB-04`, `OPS-01`) | 6 pending (`SEC-01`, `SEC-03`, `DB-POOL`, `FE-05`..`07`), 1 unverified (`ST-07`), 10 partial, 1 deferred, 1 open (`ML-05`) | CI **`52819868142`: 7/7 PASS** + Backend CI **`52819868104`: PASS**; Student & Reviewer UI E2E verified |
| Segment 13 (DB Lineage/Concurrency/Restart) | 2026-12-31 | `92bfef7` | 0 | 1 (`DB-POOL`) | 5 pending (`SEC-01`, `SEC-03`, `FE-05`..`07`), 1 unverified (`ST-07`), 10 partial, 1 deferred, 1 open (`ML-05`) | CI **`52823245754`: 7/7 PASS** + Backend CI **`52823245774`: PASS**; `VERIFY-S02-04`, `VERIFY-S02-05`, `VERIFY-S02-06` **VERIFIED** (14 `VERIFIED`, 4 `PARTIALLY_VERIFIED`, 0 `PENDING`, 1 `EXTERNALLY_BLOCKED`) |
| Segment 14A (Prod Backend Readiness) | 2026-12-31 | `da50036` | 0 | 0 (`OPS-03` kept partial) | Same as S13 (`ML-05` OPEN; `OPS-03` partial; `VERIFY-S09-02` externally blocked) | CI **`52825141932`: PASS** + Backend CI **`52825141972`: PASS**; added `render.yaml`, `.env.production.example`, `postgres://` URL normalization, `test_segment14a_deployment_readiness.py` |
| Segment 14C (Final Code Closure) | 2026-12-31 | *(pending commit)* | 0 | 7 (`SEC-03`, `ST-07`, `BE-05`, `FE-05`, `FE-07`, `ML-08`, `OPS-02`) | 2 pending (`SEC-01`, `FE-06`), 7 partial (`SEC-04`, `FE-08`, `FE-09`, `BE-03`, `BE-04`, `ML-09`, `OPS-03`), 1 deferred (`DB-05`), 1 open (`ML-05`) | Hardened `SEC-03`/`ML-08`; added `test_segment14c_closure_remediation.py`; created `CREDORA_POST_DEPLOYMENT_VERIFICATION_README.md`; 19 `VERIFY-*`: **14 `VERIFIED`, 4 `PARTIALLY_VERIFIED`, 0 `PENDING`, 1 `EXTERNALLY_BLOCKED`** |
| Segment 11D (Student UI Fix) | 2026-12-31 | *(this commit)* | 0 | 0 (`ML-05`/`OPS-03` kept) | `ML-05` OPEN; `OPS-03` partial; live 7-job re-run triggered | Fixed `inputValue()` check on `/user/student?tab=academic`; `node --check` PASS |
| FlexiCredit P1 (Audit & Foundation) | 2026-12-31 | `aa9a1c0` *(baseline)* | 0 | 0 (all historical IDs & `VERIFY-*` preserved) | `ML-05` OPEN; `OPS-03` partial; `VERIFY-S09-02` blocked | Audited full repo (`docs/implementation-priorities/`); Backend offline `196 passed, 14 skipped`; ML/data local Py3.9 `286 passed, 1 failed` (`sklearn 1.6.1`); Frontend `eslint 0E/0W`, `tsc` PASS, `next build` PASS (`20/20`); 6 ML artifact hashes verified unchanged |
| FlexiCredit P2 (Income Aggregation) | 2026-12-31 | `952de72` *(baseline)* | 0 | 0 (all historical IDs & `VERIFY-*` preserved) | `ML-05` OPEN; `OPS-03` partial; `VERIFY-S09-02` blocked | Implemented `IncomeSource`/`IncomeEvent` (head `c3d4e5f6a7b8`), `backend/app/flexicredit/`, `/api/v1/income/*`, `/user/income`; P2+model+migration `27 passed, 1 skipped`; Frontend `eslint 0E/0W`, `tsc` PASS, `next build` PASS (`21/21`); 6 ML artifact hashes verified unchanged |
| FlexiCredit P3 (Scenario Simulation) | 2026-12-31 | `7ada237` *(baseline)* | 0 | 0 (all historical IDs & `VERIFY-*` preserved) | `ML-05` OPEN; `OPS-03` partial; `VERIFY-S09-02` blocked | Implemented `IncomeSimulationRun` (head `d4e5f6a7b8c9`), `scenario_assumptions.py`, `simulation.py`, `/api/v1/income/simulations*`, `ScenarioComparisonPanel.tsx`; `SIM-BENCH-001..020` `10 passed, 1 skipped`; Frontend `eslint 0E/0W`, `tsc` PASS, `next build` PASS (`21/21`); 6 ML artifact hashes unchanged |
| Priority 3 CI Remediation (`VERIFY-S02-04`) | 2026-12-31 | `3ee15b7` *(baseline)* | 0 | 0 (`VERIFY-S02-04` updated to head `d4e5f6a7b8c9`) | `ML-05` OPEN; `OPS-03` partial; `VERIFY-S09-02` blocked | Fixed stale `b2c3d4e5f6a7` assertion in `test_segment13_postgresql_verification.py:148` exposed in CI `52924364015`; added `test_alembic_single_head_and_lineage_chain_through_priority3`; local `69 passed, 7 skipped`; Frontend `eslint 0E/0W`, `tsc` PASS, `next build` PASS (`21/21`) |
| FlexiCredit P4 (Affordability Engine) | 2026-12-31 | `6f7320a` *(baseline)* | 0 | 0 (all historical IDs & `VERIFY-*` preserved) | `ML-05` OPEN; `OPS-03` partial; `VERIFY-S09-02` blocked | Implemented `credora-affordability-v1.0.0`, `AffordabilityAssessment` (head `e5f6a7b8c9d0`), `/api/v1/affordability/*`, `AffordabilityAssessmentCard.tsx`; `AFF-BENCH-001..024` `15 passed, 1 skipped`; Frontend `eslint 0E/0W`, `tsc` PASS, `next build` PASS (`21/21`); 6 ML artifact hashes unchanged |
| FlexiCredit P5 (Comparison & Report) | 2026-12-31 | `de60de8` *(baseline)* | 0 | 0 (all historical IDs & `VERIFY-*` preserved) | `ML-05` OPEN; `OPS-03` partial; `VERIFY-S09-02` blocked | Implemented `reporting.py`, `report_pdf.py`, `/api/v1/flexicredit/*`, `FlexiCreditComparisonDashboard.tsx`, `/admin/flexicredit`; `REP-BENCH-001..020` `22 passed`; Frontend `eslint 0E/0W`, `tsc` PASS, `next build` PASS (`22/22`); 6 ML artifact hashes unchanged |
