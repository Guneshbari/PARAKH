# CREDORA Post-Deployment Verification & Release Gate Runbook

**Document Purpose:** Standalone operational verification runbook for validating CREDORA (formerly PARAKH) **after** deploying the FastAPI backend + Managed PostgreSQL 16 (e.g., via `render.yaml`) and configuring `NEXT_PUBLIC_API_URL` on the Vercel frontend (`https://credora-sable-zeta.vercel.app/`).

---

## 1. Purpose, Scope, and What This Runbook Does Not Prove

- **Scope:** Post-deployment connectivity, security headers, CORS, Alembic schema parity, Student & Gig Worker E2E journeys, Reviewer & Admin workflows, RBAC/ownership/consent negative tests, document upload edge cases, persistence/restart checks, and release gates.
- **What CI Already Proves (Not Repeated Here as Production Proof):** GitHub Actions CI proves code correctness against ephemeral Ubuntu runners + Docker Compose + PostgreSQL 16. **CI does NOT prove** live Render/Vercel TLS, CORS, environment-variable parity, persistent disk mounts, or managed DB backup/restore.
- **What This Runbook Does Not Approve:** Passing deployment smoke tests **does NOT** resolve or approve `ML-05` (missing-feature defaults governance gate).

---

## 2. Architecture & Deployment Prerequisites

- **Frontend:** Vercel Next.js 16 (`https://credora-sable-zeta.vercel.app/`)
- **Backend:** Render Docker Web Service (`backend/Dockerfile`, non-root `appuser`, Uvicorn `--proxy-headers`, `/ready` health check)
- **Database:** Managed PostgreSQL 16 (`credora-postgres`, Alembic head `b2c3d4e5f6a7`)
- **Persistent Storage:** Render Persistent Disk mounted at `/data/documents` (`UPLOAD_DIR=/data/documents`) for single-replica document uploads (or object storage before horizontal scaling).
- **Safety Rule:** Use **synthetic test identities and non-real financial evidence only**. Run destructive, concurrency, migration-rollback, and failure-injection tests **ONLY in Staging**, never against live Production.

---

## 3. Required Environment Variables & Secure Configuration Checklist

Verify in the Render & Vercel dashboards (never commit secret values to Git):

| Service | Variable | Expected Value / Policy |
| :--- | :--- | :--- |
| Render Backend | `APP_ENV` | `production` |
| Render Backend | `DEBUG` | `false` |
| Render Backend | `ENABLE_API_DOCS` | `false` |
| Render Backend | `SECRET_KEY` | Cryptographically random, >=32 chars (`generateValue: true`) |
| Render Backend | `JWT_ALGORITHM` | `HS256` |
| Render Backend | `DATABASE_URL` | Managed PG 16 connection string (`sslmode=require`) |
| Render Backend | `CORS_ORIGINS` | `https://credora-sable-zeta.vercel.app` (exact origin, never `*`) |
| Render Backend | `ASSESSMENT_ENGINE` | `ml` |
| Render Backend | `RUN_MIGRATIONS_ON_STARTUP` | `false` (run via `preDeployCommand: alembic upgrade head`) |
| Render Backend | `UPLOAD_DIR` | `/data/documents` |
| Render Backend | `MAX_UPLOAD_SIZE_BYTES` | `10485760` (10 MB) |
| Vercel Frontend | `NEXT_PUBLIC_API_URL` | `https://<your-render-backend>.onrender.com` |

---

## 4. Deployment Sequence

1. **Provision Database:** Create `credora-postgres` (PostgreSQL 16) via `render.yaml` Blueprint; verify automated backup policy is active.
2. **Deploy Backend Blueprint:** Connect `Guneshbari/PARAKH` (`main` after PR merge); Render builds `backend/Dockerfile`.
3. **Run Controlled Alembic Migration:** Verify Render `preDeployCommand` executes `alembic upgrade head` once and reaches revision `b2c3d4e5f6a7`.
4. **Verify Deployed Revision:** Confirm `alembic current` in Render Shell outputs `b2c3d4e5f6a7 (head)`.
5. **Configure Vercel:** Set `NEXT_PUBLIC_API_URL` in Vercel Project Settings → Environment Variables (`Production` & `Preview` as needed).
6. **Redeploy Frontend:** Trigger a Vercel production deployment so Next.js client/server bundles pick up `NEXT_PUBLIC_API_URL`.

---

## 5. Preflight Checks & Health/Readiness Endpoints

### `PDV-HEALTH-01` — Liveness & Readiness (`OPS-03`, `VERIFY-S09-01`, `VERIFY-S09-02`)
- **Classification:** Production-safe
- **Preconditions:** Backend deployed at `$BACKEND_URL`.
- **Command:**
  ```bash
  curl -i "$BACKEND_URL/health"
  curl -i "$BACKEND_URL/ready"
  ```
- **Expected:** `/health` returns `200 {"status":"healthy"}`; `/ready` returns `200 {"status":"ready","database":"connected"}` (zero secrets/DB URLs leaked).
- **Pass/Fail:** Both `200`; neither leaks credentials.
- **Evidence:** Sanitized HTTP status & JSON body.
- **Cleanup:** None.

---

## 6. CORS Preflight & Browser-Origin Verification

### `PDV-CORS-01` — Allowed Vercel Origin vs Disallowed Origin (`OPS-03`, `SEC-04`, `VERIFY-S09-02`)
- **Classification:** Production-safe
- **Command:**
  ```bash
  # Allowed Vercel origin
  curl -i -X OPTIONS "$BACKEND_URL/api/v1/auth/login" \
    -H "Origin: https://credora-sable-zeta.vercel.app" \
    -H "Access-Control-Request-Method: POST" \
    -H "Access-Control-Request-Headers: Content-Type,Authorization"

  # Disallowed evil origin
  curl -i -X OPTIONS "$BACKEND_URL/api/v1/auth/login" \
    -H "Origin: https://evil.example.com" \
    -H "Access-Control-Request-Method: POST"
  ```
- **Expected:** Allowed origin receives `Access-Control-Allow-Origin: https://credora-sable-zeta.vercel.app` and `Access-Control-Allow-Credentials: true`; disallowed origin does **not** receive `Access-Control-Allow-Origin: https://evil.example.com` or `*`. Missing `Access-Control-Request-Method` must not bypass origin validation.

---

## 7. Production Security Headers, API Docs Disabled, TLS, Proxy Headers, Non-Root & Storage

### `PDV-SEC-01` — Production Security & Docs Exposure (`SEC-01`, `SEC-04`, `VERIFY-S01-05`)
- **Classification:** Production-safe
- **Steps:**
  1. `curl -i "$BACKEND_URL/docs"`, `curl -i "$BACKEND_URL/redoc"`, `curl -i "$BACKEND_URL/openapi.json"` → all must return `404`.
  2. `curl -I https://credora-sable-zeta.vercel.app/` → verify `Strict-Transport-Security`, `X-Content-Type-Options`, `X-Frame-Options` / CSP headers.
  3. In Render Shell: run `id -u` (must be non-zero `appuser`), verify `ls -ld /data/documents` is writable by `appuser`, and confirm zero demo users (`demo@parakh.local`, etc.) exist in `users`.

---

## 8. Database Schema, Persistence, Backup, Restore & Restart Checks

### `PDV-DB-01` — Schema Revision, Restart Persistence & Backup/Restore (`VERIFY-S02-03`, `VERIFY-S02-06`)
- **Classification:** Staging-only for restart/restore tests; read-only `alembic current` safe in Production.
- **Steps (Staging):**
  1. Verify `alembic current` == `b2c3d4e5f6a7 (head)`.
  2. Create synthetic Student & Gig Worker applications + consent + review outcome; record IDs.
  3. Restart Render Web Service and Managed PostgreSQL (or test `pg_dump` → restore to disposable staging DB).
  4. Verify `/ready` returns `200` and all recorded IDs, FKs, and statuses survive with zero duplicates.
- **Cleanup:** Delete synthetic staging test records.

---

## 9. Student End-to-End Verification (`VERIFY-S06-01`, `ST-01`–`ST-08`)

### `PDV-STU-01` — Synthetic Student Full Journey
- **Classification:** Staging-only (or controlled synthetic QA account with post-test deletion)
- **Preconditions:** Synthetic Student account (`APPLICANT`, `applicant_segment=STUDENT`).
- **Steps:**
  1. Login via `https://credora-sable-zeta.vercel.app/login?role=applicant`.
  2. Verify navigation shows Student Workspace (`/user/student`) and `STUDENT SEGMENT` badge (no email heuristic).
  3. Populate Academic Profile, Funding, Expenses, and Liquidity; submit application + check DPDP consent on `/user/student?tab=apply`.
  4. Trigger assessment and reload `/user/applications/<id>`.
- **Expected:** `credora-student-deterministic v1.2.0` runs; `risk_probability` is `null`; persisted records survive reload.
- **Boundary Checks (Staging):** Insufficient evidence, limited evidence, sufficient evidence, stale liquidity (`> MAX_LIQUIDITY_EVIDENCE_AGE_DAYS`), `₹0.00` recurring expense (must fail sufficiency), `ONE_TIME`/inactive/ended funding (excluded from monthly score), and unverified vs verified provenance (`ST-08` preserves original provenance).

---

## 10. Gig Worker End-to-End Verification (`VERIFY-S06-01`, `ML-01`–`ML-09`)

### `PDV-GIG-01` — Synthetic Gig Worker Journey & Telemetry Boundaries
- **Classification:** Staging-only
- **Steps:**
  1. Login as synthetic `GIG_WORKER` account; verify `/user/dashboard` and segment `GIG_WORKER`.
  2. Create application, grant DPDP consent, and run assessment **without** sufficient telemetry (`observed_days < 30`, `payout_count < 4`, `group_count < 2`).
  3. Verify UI displays `INSUFFICIENT` and `credit_score === null` (no fabricated score).
  4. Submit valid multi-source telemetry (`>=30` days, `>=4` payouts, `>=2` groups) including edge cases: duplicate payouts, unsorted timestamps, negative/`NaN`/`Inf` values (filtered/guarded), legitimate `0.0` values (preserved), and missing optional features.
- **Expected:** Frozen LightGBM pipeline runs cleanly and persists assessment + SHAP explanation.

---

## 11. Reviewer End-to-End Verification (`FE-05`, `VERIFY-S07-01`)

### `PDV-REV-01` — Queue, Single-POST Decision, Document Request & Escalation
- **Classification:** Staging-only
- **Steps:**
  1. Login via `/login?role=reviewer` with synthetic `REVIEWER` account.
  2. Open `/admin/applications/<id>`, open Browser DevTools Network tab.
  3. Submit `RECORD_OUTCOME` (and test `REQUEST_VERIFICATION` / `ESCALATED` on separate test apps).
- **Expected:** Exactly **1 `POST /api/v1/applications/<id>/reviews`** per click (double-click disabled while `isSubmitting`); status updates (`COMPLETED`, `MANUAL_REVIEW`, `UNDER_REVIEW`); persists across reload; `audit_logs` records `REVIEW_CREATED`.

---

## 12. Admin End-to-End Verification (`VERIFY-S07-01`)

### `PDV-ADM-01` — Admin Portal Login, Analytics, Audit Logs & Model Insights
- **Classification:** Staging-only (read-only page loads safe in Prod)
- **Steps:**
  1. Login via `/login?role=admin` with synthetic `ADMIN` account.
  2. Verify `/admin/dashboard`, `/admin/analytics`, `/admin/audit-logs`, `/admin/model-insights` render real backend data with zero console/5xx errors.
  3. Verify `ADMIN` is rejected on `/login?role=reviewer` and `REVIEWER` is rejected on `/login?role=admin`.

---

## 13. RBAC, Tenant Isolation, Ownership, Consent & Audit-Log Negative Tests

### `PDV-NEG-01` — Cross-User & Cross-Role Isolation (`SEC-02`, `DPDP-01`, `ST-07`, `BE-05`, `VERIFY-S01-01`)
- **Classification:** Staging-only
- **Checks:**
  1. Unauthenticated access to `/user/dashboard`, `/user/student`, `/admin/dashboard` redirects to `/login`.
  2. Student A requesting Student B's `/api/v1/applications/<id>`, documents, or `/students/*` returns `403` and persists `OWNERSHIP_VIOLATION` in `audit_logs` (`ST-07`).
  3. Gig Worker A requesting Gig Worker B's application returns `403`.
  4. `APPLICANT` calling `/api/v1/audit-logs`, `/api/v1/analytics/portfolio`, `/api/v1/model-versions` (`POST`), `/fairness-audit`, `/global-shap` returns `403`.
  5. `REVIEWER` calling `POST /api/v1/users` (Admin creation) or `POST /api/v1/model-versions` returns `403`.
  6. Assessment without granted consent, or with revoked/mismatched consent, returns `403`/`422` (`DPDP-01`; `?enforce_consent=false` ignored in `production`).

---

## 14. Upload / Document Handling & Storage Edge Cases (`SEC-03`, `FE-06`, `VERIFY-S03-01`)

### `PDV-UPL-01` — Document Upload & Download Sanitization
- **Classification:** Staging-only
- **Steps:**
  1. Request document as Reviewer (`REQUEST_VERIFICATION`); upload valid PDF (`<= 10 MB`) as Applicant; verify `GET /applications/{id}/document-requests/pending-check` updates and download returns `200`.
  2. Test negative cases: file `> 10 MB` (`413`/`422`), `0-byte` empty file, unsupported MIME/extension, malformed file content, Unicode filename (`रसीद_2026.pdf` → RFC 5987 `filename*=UTF-8''...`), path traversal (`../../etc/passwd`), CRLF injection (`evil"\r\nSet-Cookie: a=b`), and storage permission failure (`500` without leaking server paths).

---

## 15. Authentication, Token Expiry, Refresh/Logout & Unauthorized Behaviour (`JWT-BCRYPT`, `VERIFY-S08-01`)

### `PDV-AUTH-01` — Token & Session Lifecycle
- **Classification:** Staging-only
- **Checks:** Expired JWT, malformed JWT, wrong-signature JWT, deactivated user JWT (`SEC-02`) → all return `401`. On `401` or UI Logout, verify TanStack Query/client cache is cleared and switching from User A → User B never displays User A's cached data.

---

## 16. Assessment Evidence Sufficiency & Boundary Cases

Covered in Sections 9 (`PDV-STU-01`) and 10 (`PDV-GIG-01`) above. Both `STUDENT` (`v1.2.0`) and `GIG_WORKER` (`volatility_aware_risk_model v1.0.0`) pipelines must remain strictly isolated.

---

## 17. Network Failures, Database Outages, Retries, Duplicate Submissions & Concurrent Requests

### `PDV-RES-01` — Resilience & Concurrency (`VERIFY-S02-05`)
- **Classification:** Staging-only
- **Checks:**
  1. Simulated DB outage: `/health` stays `200`, `/ready` returns `503`.
  2. Concurrent application updates & concurrent review submissions (`SELECT ... FOR UPDATE`) yield 1 review and consistent state.
  3. Duplicate application / duplicate consent / double-click review submission / browser refresh or navigation during pending request: UI shows loading/error state cleanly without duplicate POSTs or silent success.
  4. `4xx`/`5xx`/network timeout shows clear user-facing error banner and allows safe retry.

---

## 18. Responsive Browser Checks & Console/Network Error Inspection (`VERIFY-S06-01`, `VERIFY-S07-01`)

### `PDV-UI-01` — Viewport & Console Gate
- **Classification:** Production-safe (read-only pages) / Staging (authenticated flows)
- **Viewports:** `360x800`, `768x1024`, `1280x720`, `1440x900`.
- **Expected:** Zero horizontal overflow (`scrollWidth <= innerWidth`), zero uncaught `pageerror`/React hydration errors, zero unexpected `5xx` responses.

---

## 19. Rollback & Recovery Procedures

1. **Application Rollback:** In Render Dashboard → `credora-backend` → **Deploys**, select the last known-good deploy and click **Rollback to this deploy**.
2. **Database Migration Rollback (Staging first; Production only with verified backup):**
   - Take a fresh `pg_dump` snapshot before any rollback.
   - Run `alembic downgrade <target_rev>` only if schema changes are backward-incompatible; otherwise roll back application image first.
3. **Document Storage Recovery:** Restore `/data/documents` from Render Persistent Disk snapshot before re-enabling uploads.

---

## 20. Evidence Capture Template & Pass/Fail Criteria

For every executed `PDV-*` test, record in your release sign-off log (redacting all JWTs, passwords, and PII):
- **Test ID / Linked `VERIFY-*` & Finding ID**
- **Environment:** (`Staging` or `Production`), Timestamp (UTC), Git SHA
- **Sanitized Request/Response / Screenshot / DB Query Count**
- **Result:** `PASS` / `FAIL` / `BLOCKED`

---

## 21. Release Gates & Unresolved Governance Risks

- **Gate 1 (Code & CI):** All 7 `CREDORA Full-Stack CI` jobs and `Backend Regression & Integrity CI` pass on `main`.
- **Gate 2 (Deployment & Parity — `OPS-03`, `VERIFY-S09-02`):** `PDV-HEALTH-01`, `PDV-CORS-01`, `PDV-SEC-01`, `PDV-DB-01`, `PDV-STU-01`, `PDV-GIG-01`, `PDV-REV-01`, `PDV-ADM-01`, `PDV-NEG-01`, `PDV-UPL-01`, `PDV-AUTH-01`, `PDV-UI-01` pass against Staging/Production.
- **Gate 3 — UNRESOLVED MODEL GOVERNANCE GATE (`ML-05` — `OPEN`):**
  - **Finding:** Missing optional features in `ml_model_adapter.py` / `pipeline.py` currently use optimistic defaults rather than `NaN`.
  - **Measured Synthetic Impact (`n=200`):** Mean PD `0.0061` (defaults) vs `0.0308` (`NaN`); `195/200` (97.5%) predictions optimistic; max `|Δscore| = 294.0`.
  - **Release Rule:** **Deployment testing CANNOT approve or resolve `ML-05`.** Production release for live external Gig Worker credit scoring requires an explicit, signed ML Governance sign-off either accepting the current default behavior or authorizing a separately tested `NaN` imputation update.

---

## 22. Mapping from Deployment-Dependent `VERIFY-*` & Findings to Test Procedures

| ID | Status | Linked Post-Deployment Test(s) |
| :--- | :---: | :--- |
| `OPS-03` / `VERIFY-S09-02` | `PARTIALLY_REMEDIATED` / `EXTERNALLY_BLOCKED` | `PDV-HEALTH-01`, `PDV-CORS-01`, `PDV-SEC-01` |
| `SEC-01` / `VERIFY-S01-05` | `VERIFICATION_PENDING` | `PDV-SEC-01` (verify `APP_ENV=production` + 0 demo accounts on Render) |
| `FE-06` / `VERIFY-S06-01` | `VERIFICATION_PENDING` / `PARTIALLY_VERIFIED` | `PDV-STU-01`, `PDV-GIG-01`, `PDV-UPL-01`, `PDV-UI-01` |
| `VERIFY-S07-01` | `PARTIALLY_VERIFIED` | `PDV-REV-01`, `PDV-ADM-01`, `PDV-UI-01` |
| `VERIFY-S08-01` | `PARTIALLY_VERIFIED` | `PDV-AUTH-01`, `PDV-SEC-01`, `PDV-UI-01` |
| `ML-05` | `OPEN` | Governance Gate 3 (Section 21) — cannot be closed by deployment testing |
