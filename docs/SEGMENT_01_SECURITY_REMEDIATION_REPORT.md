# Segment 01 — Authentication, Authorization & Security Hardening Report

**Repository:** `Guneshbari/PARAKH` (CREDORA)  
**Branch:** `inti-dev`  
**Date:** 2026-12-30  
**Reference:** [CREDORA_END_TO_END_GAP_ANALYSIS.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/CREDORA_END_TO_END_GAP_ANALYSIS.md)

---

## 1. Executive Summary

Segment 01 remediated all confirmed authentication, authorization, JWT/bcrypt hardening, production configuration, DPDP consent bypass, upload safety, reviewer-notes leakage, and frontend session-expiry findings identified in the end-to-end gap analysis — strictly preserving existing Student assessment logic, Gig Worker ML pipelines, frozen model artifacts, and the stateless HS256 JWT architecture.

## 2. Original Gap Analysis Findings Addressed

| Finding ID | Severity | Status | Summary |
| :--- | :---: | :--- | :--- |
| **SEC-01** | HIGH | Fixed | `.env.example` switched to safe `APP_ENV=development` default; `docker-entrypoint.sh` gates demo seeding to non-production and disables unconditional password resets. |
| **SEC-02** | MEDIUM | Fixed | `POST /api/v1/users` verifies active DB user & `ADMIN` role instead of trusting stale JWT `role` claims; `PATCH /api/v1/users/{id}` prevents non-admins from toggling `is_active`. |
| **SEC-03** | MEDIUM | Fixed | `POST .../submission` streams uploads in 64 KB chunks with `MAX_UPLOAD_SIZE_BYTES` cap (HTTP 413); `GET .../submission/file` sanitizes `Content-Disposition` filename. |
| **SEC-04** | LOW | Partially Fixed | Env-configurable `CORS_ORIGINS` (wildcard rejected in prod), `DEBUG=True` rejected in prod, `JWT_ALGORITHM` locked to `HS256`, OpenAPI docs disabled in prod by default. Login rate limiting remains open. |
| **DPDP-01** | HIGH | Fixed (Prod) | Both `POST .../assess` and `POST .../financial-signals` default `check_consent=True` and reject disabling consent (`?enforce_consent=false` / `?require_consent=false`) with HTTP 403 when `APP_ENV=production`. |
| **ST-03** | MEDIUM | Fixed | Redacted `reviewer_notes` for `APPLICANT` on student `PATCH` endpoints and cleared `reviewer_notes = None` in `StudentService._invalidate_verification()`. |
| **ST-07** | LOW | Fixed | Recorded `AuditAction.OWNERSHIP_VIOLATION` / `ACCESS_DENIED` on student 403 denials. |
| **BE-05** | LOW | Partially Fixed | Restricted `REVIEWER` from creating applicant profiles or applications for other users. |
| **FE-08** | MEDIUM | Partially Fixed | Added `api.setOnUnauthorized()`, wired mid-session 401 logout/redirect in `AuthContext.tsx`, fixed `ADMIN` mismatch copy, added `Secure` cookie flag on HTTPS. |

## 3. Root Cause Analysis & Remediation Details

### 3.1 Authentication & JWT (`backend/app/core/security.py`)
- Enforced `ALLOWED_JWT_ALGORITHMS = ("HS256",)` on both `create_access_token` and `decode_access_token`.
- Enforced `require: ["exp", "sub", "iat", "nbf"]` with explicit signature/exp/nbf/iat verification and string type checks on `sub` and `role`.
- Blocked `extra_claims` from overriding reserved claims (`sub`, `role`, `type`, `iat`, `nbf`, `exp`).
- **Stateless limitation note:** No refresh-token architecture exists or was added. Logout clears client storage/cookies only; server-side token revocation before expiry is not supported by stateless HS256 JWTs.

### 3.2 Password Security (`backend/app/core/security.py`, `backend/app/schemas/user.py`)
- Prevented bcrypt's silent 72-byte UTF-8 truncation by raising `ValueError` in `hash_password`, returning `False` in `verify_password`, and rejecting `>72` UTF-8 byte passwords in `UserCreate` and `UserUpdate`.
- Caught `(ValueError, TypeError, UnicodeEncodeError)` safely in `verify_password`.

### 3.3 Authorization & RBAC (`users.py`, `applicants.py`, `applications.py`, `students.py`, `services/student.py`)
- `users.py`: DB lookup verifies `caller.is_active` and `caller.role == UserRole.ADMIN` when creating `REVIEWER`/`ADMIN` accounts; blocks non-admins from changing `is_active`.
- `applicants.py` & `applications.py`: Blocks `REVIEWER` from acting on behalf of another user account/profile.
- `students.py` & `services/student.py`: Redacts `reviewer_notes` for `APPLICANT` on `PATCH` endpoints, clears stale notes on material edit invalidation, and emits audit events on 403 denials.

### 3.4 Configuration & Docker Security (`config.py`, `main.py`, `.env.example`, `docker-entrypoint.sh`)
- `Settings`: Added `CORS_ORIGINS` parser, `ENABLE_API_DOCS`, locked `JWT_ALGORITHM == "HS256"`, rejected `DEBUG=True` and wildcard `CORS_ORIGINS` in production.
- `main.py`: Wired env-driven CORS allowlist, narrowed methods/headers, disabled `/docs`/`/redoc`/`/openapi.json` when `APP_ENV=production`.
- `docker-entrypoint.sh`: Skips all demo user/profile seeding when `APP_ENV=production`; only resets demo passwords in dev when `RESET_DEMO_PASSWORDS=true`.
- `.env.example`: Defaults `APP_ENV=development` with clear production override instructions and `CORS_ORIGINS`.

### 3.5 Frontend Auth Hardening (`frontend/packages/api/index.ts`, `frontend/apps/web/components/auth/AuthContext.tsx`)
- Added `setOnUnauthorized(handler?: () => void)` on `ParakhApiClient`.
- Registered global 401 handler in `AuthContext.tsx` clearing token/session/cookie and redirecting to `/login` (avoiding loops on `/login`, `/signup`, `/`).
- Fixed role-mismatch error messaging to handle `ADMIN`, `REVIEWER`, and `APPLICANT`.
- Added `; Secure` cookie flag on HTTPS.

## 4. Files Modified / Added

- `backend/app/core/security.py`
- `backend/app/core/config.py`
- `backend/app/main.py`
- `backend/app/schemas/user.py`
- `backend/app/api/v1/users.py`
- `backend/app/api/v1/applicants.py`
- `backend/app/api/v1/applications.py`
- `backend/app/api/v1/assessments.py`
- `backend/app/api/v1/financial_signals.py`
- `backend/app/api/v1/students.py`
- `backend/app/api/v1/document_requests.py`
- `backend/app/services/student.py`
- `backend/docker-entrypoint.sh`
- `.env.example`
- `frontend/packages/api/index.ts`
- `frontend/apps/web/components/auth/AuthContext.tsx`
- `backend/tests/test_segment01_security.py` *(new)*
- `docs/CREDORA_END_TO_END_GAP_ANALYSIS.md` *(updated with Section 22)*
- `docs/SEGMENT_01_SECURITY_REMEDIATION_REPORT.md` *(new)*

## 5. Test Execution Results

- **`python3 -m py_compile` (all 12 modified backend Python files):** Exited `0` (clean).
- **`cd backend && python3 -m pytest tests/test_segment01_security.py tests/test_student_workflow.py tests/test_consent_privacy.py tests/test_services.py tests/test_schemas.py -v --tb=short`:**
  **`69 passed, 8 skipped, 14 warnings in 6.07s`**
  - 6 skipped router tests in `test_segment01_security.py` require `python-multipart` (absent in local Python 3.9; installed in Docker/CI).
  - 2 skipped live PostgreSQL tests (no local Postgres instance).
- **Frontend build/typecheck:** Blocked by environment (`frontend/node_modules` missing, offline sandbox) and pre-existing merge fallout `FE-01`–`FE-06` (out of scope for Segment 01; targeted for subsequent segment).

## 6. Remaining Open Items (Out of Scope for Segment 01)

- Login brute-force rate limiting (`SEC-04`).
- Next.js `middleware.ts` server-side route protection (`FE-08`).
- Document-request merge fallout (`BE-01`, `DB-01`, `BE-02`, `FE-01`–`FE-06`).
- ML pipeline & global SHAP defects (`ML-01`–`ML-09`).
- Student engine calculation bugs (`ST-01`, `ST-02`).
- Expanding CI beyond `tests/test_student_workflow.py` (`OPS-02`).

## 7. Security Acceptance Criteria Status

- Valid/invalid credentials, HS256 allowlist, `exp`/`nbf`/`iat`/`sub` validation, reserved-claim protection: **PASS (verified by unit tests)**.
- Bcrypt 72-byte limit & malformed hash safety: **PASS (verified by unit tests)**.
- Production `SECRET_KEY`, `DATABASE_URL`, `DEBUG=False`, no wildcard CORS: **PASS (verified by unit tests)**.
- Stale-JWT admin creation block, `is_active` lock, reviewer cross-user block, DPDP prod consent lock, student `PATCH` `reviewer_notes` redaction: **IMPLEMENTED & COMPILE-CHECKED (router tests run automatically when `python-multipart` is present)**.
- Zero changes to Student assessment calculations, Gig Worker ML pipeline, or frozen model artifacts: **CONFIRMED**.
