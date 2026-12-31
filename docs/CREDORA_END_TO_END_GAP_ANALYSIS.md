# CREDORA End-to-End Repository Audit, Gap Analysis & Verification Report

**Project:** CREDORA (formerly PARAKH) — Explainable, DPDP-Compliant Alternative Credit Assessment Platform  
**Repository:** `/home/mandar/Desktop/mandar/Hackathons/PARAKH` (`origin`: `git@github.com:Guneshbari/PARAKH.git`)  
**Audited Branch / Commit:** `inti-dev` @ `7b10ef2` (merge of `origin/main` `648b7a3` into `44de28a` using `-X theirs`)  
**Local `main` / `origin/main`:** `648b7a3`  
**Audit Date:** 2026-12-30  
**Audit Mode:** Strictly **Read-Only** (no application source code, tests, configs, schemas, or ML artifacts were modified)

---

## 1. Executive Summary

CREDORA has a strong architectural foundation: a clean layered FastAPI backend (`api → schemas → services → repositories → models`), a dedicated deterministic student assessment engine (`credora-student-deterministic v1.2.0`), an integrated gig-worker LightGBM + TreeSHAP ML pipeline (`volatility-aware-risk-model v1.0.0`) with exact 64-column feature-order parity between preprocessor and model, PostgreSQL 16 + Alembic schema management, and a Next.js 16 + React 19 web frontend.

However, **the current `inti-dev` branch (`7b10ef2`) is NOT runnable or deployable** due to **merge fallout** from merging `origin/main` (`648b7a3`) into `44de28a` (`feat(documents): implement complete document verification lifecycle across phases 1-5`) with `-X theirs`, alongside **pre-existing high-severity functional, security, ML, and DPDP issues** present on `origin/main`.

### Headline Findings by Severity (De-duplicated)

| Severity | Count | Summary of Key Issues |
| :--- | :---: | :--- |
| **CRITICAL** | **9** | Missing `app.models` exports crashing Alembic; forked Alembic migration graph (2 heads); `compute_global_shap()` imputing all 9 `feat_eng_*` features to constants; 6 broken frontend files from `-X theirs` merge preventing TypeScript compilation/build |
| **HIGH** | **7** | Shadowed `/document-requests/pending-check` route + `TypeError`; DPDP consent bypass (`?enforce_consent=false`) and default-off on financial signals; unsorted telemetry corrupting time-order features; undeduplicated/unvalidated telemetry events; `.env.example` failing prod startup validation + `docker-entrypoint.sh` resetting demo passwords on every restart; unpinned ML deps causing sklearn `1.9.1` vs `1.6.1` failure; CI running only `tests/test_student_workflow.py` |
| **MEDIUM** | **13** | Stale-JWT admin creation check; student `eligible_records` including `ONE_TIME`/inactive records; `₹0.00` recurring expenses passing sufficiency gate; unredacted `reviewer_notes` on student `PATCH`; upload RAM buffering + `Content-Disposition` header interpolation; ORM vs DB cascade drift on `operational_alerts`; optimistic defaults in `MLModelAdapter`; truthy `or` dropping legitimate `0.0`s; timezone truncation & unclamped `explicit_observed_days`; `model_version.py` wrong config/audit action; risk-tier cutoff inconsistency; `AssessmentService` fallback/dead check; `docker-compose.yml` missing `UPLOAD_DIR` + root Dockerfiles |
| **LOW** | **11** | `viewonly` relationship mismatch; orphaned consents allowed; missing upper bound on student amounts; unused `MAX_LIQUIDITY_EVIDENCE_AGE_DAYS`; `date.today()` vs UTC; missing 403 audit logs on student routes; minor RBAC gaps on `POST /applicants`, `POST /applications`, `GET /model-versions`; hardcoded CORS / always-on OpenAPI docs; `optional_candidates` off-by-one (17 vs 18); `utilization` clipping `total_dti` to `[0, 1]`; doc/branding drift (`PARAKH` vs `CREDORA`) |
| **INFORMATIONAL** | **4** | Redundant unique index in `f1a2b3c4d5e6`; provenance/verification coupling on verify; unused `@tanstack/react-query` / missing workspace dep `@parakh/api` & `typecheck` script / no `vercel.json`; non-runnable `frontend/apps/mobile` static prototype |
| **TOTAL** | **44** | **All findings backed by exact code, test, or programmatic evidence** |

### Core Workflow Reliability Verdict

- **Can `inti-dev` build/migrate right now?** **No.** Frontend fails TypeScript compilation across 6 files; Alembic fails on import (`DocumentRequest`) and has 2 divergent heads.
- **Does the student deterministic engine work?** **Mostly yes** (`tests/test_student_workflow.py` passes), with 3 meaningful medium-severity bugs (`ONE_TIME`/inactive pollution of `avg_prov`, `₹0.00` recurring expense passing gate, unredacted `reviewer_notes` on `PATCH`).
- **Does the gig-worker ML inference pipeline work?** **Core local inference works** (299/300 ML/data/benchmark tests pass; 64-column order matches exactly; sufficiency gate short-circuits to `INSUFFICIENT`/`None`), **but** global SHAP (`compute_global_shap()`), unsorted/undeduplicated telemetry, and unpinned sklearn artifacts are serious defects.
- **Is the platform production-ready?** **No.** DPDP consent bypass, hardcoded/resetting demo credentials, stale-JWT admin creation, hardcoded localhost CORS, no login rate limiting, no Next.js middleware, and missing CI coverage must be resolved first.

---

## 2. Audit Scope and Methodology

### Components Inspected
- **Backend (`backend/app/`):** All routers (`api/v1/*.py`), `api/deps.py`, `api/errors.py`, `main.py`, `core/` (`config.py`, `security.py`, `database.py`, `audit_events.py`), all SQLAlchemy models (`models/*.py`), all Alembic migrations (`alembic/versions/*.py`, `alembic/env.py`), services (`student.py`, `assessment.py`, `model_version.py`, `storage.py`, `consent.py`, etc.), and assessment engines (`student_engine.py`, `pipeline.py`, `ml_model_adapter.py`, `ml_engine.py`, `mock.py`, `factory.py`, `schemas.py`).
- **Frontend (`frontend/`):** Shared packages (`@parakh/api`, `@parakh/types`, `@parakh/validation`, `@parakh/design-tokens`), all Next.js App Router pages (`apps/web/app/**`), auth/layout components (`AuthContext.tsx`, `RouteGuard.tsx`, `Sidebar.tsx`, `MobileNav.tsx`), `package.json`, `next.config.ts`, `tsconfig.json`, and `apps/mobile/`.
- **ML & Benchmarks (`src/ml/`, `models/artifacts/`, `benchmarks/`):** `predictor.py`, `input_validator.py`, `output_formatter.py`, `preprocessing.py`, `feature_derivation.py`, `FINAL_MODEL.json`, metadata JSONs, joblib artifacts, and benchmark scripts.
- **Infrastructure & CI:** `docker-compose.yml`, `backend/Dockerfile`, `frontend/Dockerfile`, `backend/docker-entrypoint.sh`, `.env.example`, `.github/workflows/backend-ci.yml`, `backend/requirements.txt`, `requirements-ml.txt`.
- **Documentation:** `README.md`, `backend/README.md`, `src/ml/README.md`, `benchmarks/README.md`, `frontend/apps/web/README.md`, `backend/docs/ML_BOUNDARY.md`, and `docs/*.md`.

### Tools & Commands Executed (Read-Only)
1. `git status && git branch -vv && git log -1 --oneline`
2. `grep -En "^(revision|down_revision)" backend/alembic/versions/*.py`
3. `python3 -m pytest tests/ml tests/data tests/benchmarks -q --tb=short`
4. `python3 -m pytest tests/ml tests/data tests/benchmarks/test_benchmark_metrics.py -q --tb=short`
5. `cd backend && python3 -m pytest -q --tb=short`
6. `cd backend && python3 -m pytest tests/test_assessment_engine.py tests/test_consent_privacy.py tests/test_database.py tests/test_migrations.py tests/test_ml_boundary.py tests/test_ml_integration.py tests/test_mock_assessment_engine.py tests/test_models.py tests/test_persistence.py tests/test_repositories.py tests/test_schemas.py tests/test_services.py tests/test_student_workflow.py -q --tb=short`
7. Programmatic verification of `credit_risk_preprocessor.joblib`, `volatility_aware_risk_model.joblib`, `FINAL_MODEL.json`, and `synthetic_credit_applications.parquet` schemas.

### Environmental Limitations (Unverified Areas)
- **No `frontend/node_modules` / offline sandbox (`ENOTFOUND`):** Could not run `tsc --noEmit`, `npm run build`, or live browser UI/E2E interactions against `localhost:3000` or `https://credora-sable-zeta.vercel.app/`. Frontend TypeScript/merge errors were verified directly from source.
- **No `psql` / live PostgreSQL instance:** Could not execute live `alembic upgrade head`, concurrent write tests, or full E2E DB persistence verification against PostgreSQL 16.
- **Local Python 3.9.25 missing `python-multipart` and `seaborn`:** Prevented collection of 24 FastAPI route test files importing `app.main` (which mounts `document_requests.py`) and `tests/benchmarks/test_impact_benchmark.py`. Both packages *are* declared in `backend/requirements.txt` and `requirements-ml.txt`, respectively.
- **Local `scikit-learn 1.6.1` vs artifact version `1.9.1`:** Triggered `InconsistentVersionWarning` and caused `test_predicted_probabilities_bounded` to fail.
- **Note on `git` state:** Working tree was clean at audit start (`inti-dev` @ `7b10ef2`). No files were modified except creating this report.

---

## 3. Reconstructed System Architecture

```mermaid
flowchart TB
    Browser["Web Browser (Next.js 16 / React 19)"]
    API["FastAPI Backend (/api/v1)"]
    Auth["HS256 JWT + bcrypt RBAC"]
    Consent["DPDP Consent Service"]
    DB[("PostgreSQL 16 + Alembic")]
    Storage["Local Volume (/data/documents)"]

    subgraph Gig["GIG_WORKER Segment"]
        Tel["TelemetryFeaturePipeline (40 base)"]
        FE["FeatureEngineer (+9 feat_eng_*)"]
        Prep["CreditRiskPreprocessor (64 cols)"]
        LGBM["LightGBM v1.0.0 + TreeSHAP"]
        Tel --> FE --> Prep --> LGBM
    end

    subgraph Student["STUDENT Segment"]
        SE["credora-student-deterministic v1.2.0"]
    end

    Browser -->|"HTTP/JSON via @parakh/api"| API
    API --> Auth
    API --> Consent
    API --> DB
    API --> Storage
    API -->|"GIG_WORKER"| Tel
    API -->|"STUDENT"| SE
    LGBM -->|"JSONB explanation"| DB
    SE -->|"score + sufficiency tier"| DB
```

### Key Architectural Observations
- **Dual-Segment Isolation:** `GIG_WORKER` routes through `TelemetryFeaturePipeline` → `MLModelAdapter` → `RiskPredictor`; `STUDENT` routes through `student_engine.py` (`credora-student-deterministic v1.2.0`). No cross-contamination of student data into the gig-worker LightGBM model was found.
- **Backend Layers:** Cleanly separated `api/v1/` (14 routers), `schemas/`, `services/`, `repositories/`, `models/`, and `assessment/`.
- **Frontend Shared Packages:** `@parakh/api` (client + adapters + transport types), `@parakh/types` (domain types), `@parakh/validation` (Zod schemas — only `ApplicationFormSchema` used), `@parakh/design-tokens` (dual-theme tokens).
- **Deployment Topology:** Local `docker-compose.yml` runs `postgres` (internal `parakh_network`), `backend` (`:8000`), and `frontend` (`:3000`). Vercel hosts the frontend (`https://credora-sable-zeta.vercel.app/`), with no `vercel.json` in the repo.

---

## 4. Implementation Verification Matrix

| Feature | Expected Implementation | Actual Implementation | Evidence | Verification Result | Identified Gap |
| :--- | :--- | :--- | :--- | :--- | :--- |
| Document Verification Lifecycle | Full request/upload/review across backend & frontend | Backend router exists; merge `7b10ef2` wiped frontend types/adapters/state and `app.models` exports | `backend/app/models/__init__.py`, `frontend/packages/{types,api}/*`, `tests/test_migrations.py` | **IMPLEMENTED_BUT_BROKEN** | Missing exports, undefined symbols, shadowed route, `TypeError` |
| Alembic Migrations | Single linear upgrade path to `head` | Forked into 2 heads after `b7c1e9a24d03` (`e7f5b0c34d16` & `f1a2b3c4d5e6`) | `backend/alembic/versions/*.py` | **IMPLEMENTED_BUT_BROKEN** | Import crash + missing merge migration |
| Student Deterministic Engine | `credora-student-deterministic v1.2.0` with strict gates | Engine implements gates, 90-day freshness, `ONE_TIME` exclusion | `backend/app/assessment/student_engine.py`, `test_student_workflow.py` (passed) | **IMPLEMENTED_AND_VERIFIED** (with bugs) | `avg_prov` pollution, ₹0 expense gate bypass, unredacted `PATCH` notes |
| Gig Worker ML Pipeline | 40 base + 9 interaction → 64 cols → LightGBM + TreeSHAP | Preprocessor & model match exact 64-column order; sufficiency gate works | Programmatic check + 299/300 ML/data tests passed | **IMPLEMENTED_AND_VERIFIED** (with bugs) | Unsorted/undeduplicated telemetry, optimistic defaults, unpinned sklearn |
| Global TreeSHAP Insights | Global SHAP across full 64-feature pipeline | `compute_global_shap()` skips `FeatureEngineer.transform()` | `backend/app/services/model_version.py:485-491` | **IMPLEMENTED_BUT_BROKEN** | All 9 `feat_eng_*` imputed to constant medians |
| DPDP Consent Enforcement | Mandatory active consent before ingestion/assessment | `assess` allows `?enforce_consent=false`; `financial-signals` defaults to `False` | `assessments.py:34-53`, `financial_signals.py:48` | **IMPLEMENTED_BUT_BROKEN** | Bypassable / default-off consent enforcement |
| Auth & RBAC | HS256 JWT + bcrypt + strict role checks | Clean JWT/bcrypt; `POST /users` trusts stale JWT role claim; no login rate limit | `security.py`, `users.py:30-43`, `auth.py` | **PARTIALLY_IMPLEMENTED** | Stale admin token privilege escalation; no brute-force protection |
| Reviewer / Admin Portals | Queue, dossier, analytics, alerts, audit logs | Backend routes properly gated; frontend `[id]/page.tsx` broken by merge | `analytics.py`, `audit.py`, `operational_alerts.py`, `admin/applications/[id]/page.tsx` | **IMPLEMENTED_BUT_BROKEN** | Compile failures & double `createReview` call |
| Frontend Web Build | Clean TypeScript + Next.js build | 6 files fail compilation after `7b10ef2` (`-X theirs`) | Source inspection (no `node_modules` in sandbox) | **IMPLEMENTED_BUT_BROKEN** | Restore document types/adapters/state |
| Mobile App (`apps/mobile`) | Functional React Native / Expo app | Static prototype with hardcoded mocks, no `package.json`/`app.json`/`tsconfig.json` | `frontend/apps/mobile/app/index.tsx` | **DOCUMENTED_ONLY** | Not runnable; legacy `PARAKH` branding |
| CI Pipeline | Automated verification of backend, ML & frontend | Only runs `pytest tests/test_student_workflow.py -v` | `.github/workflows/backend-ci.yml:25-28` | **PARTIALLY_IMPLEMENTED** | Missing ML, legacy backend, and frontend CI |
| Vercel Deployment | Connected to live backend & DB | URL provided externally; no `vercel.json` in repo; unverified live | Repo inspection | **BLOCKED_BY_ENVIRONMENT** | Cannot confirm live backend connectivity |

---

## 5. Frontend Audit Findings

### FE-01 — Deleted Document-Request Domain Types in `@parakh/types`
- **Severity:** CRITICAL | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `frontend/packages/types/index.ts:232-273`
- **Explanation:** Commit `7b10ef2` (`-X theirs`) dropped `DocumentType`, `AllowedFileType`, `DocumentRequestStatus`, `SubmittedDocument`, `DocumentSubmissionResult`, `DocumentRequest`, and `DocumentReviewInput` from `44de28a`. Lines 232–273 now only contain `OperationalAlert*` and `AuditLogEntry`.
- **Impact:** Breaks compilation across `@parakh/api` and both application detail pages.
- **Recommended Resolution:** Restore all document-request domain types alongside `OperationalAlert*` and `AuditLogEntry`.

### FE-02 — Undefined Backend Document-Request Transport Types in `@parakh/api/types.ts`
- **Severity:** CRITICAL | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `frontend/packages/api/types.ts:302, 311, 401`
- **Explanation:** References `BackendDocumentRequestNestedCreate` (line 302), `BackendDocumentRequestResponse` (lines 311, 401) without defining or importing them anywhere in the file.
- **Recommended Resolution:** Restore the `BackendDocument*` interfaces and enums from `44de28a`.

### FE-03 — Missing Imports/Adapters in `@parakh/api/index.ts` & Raw `fetch` Bypass
- **Severity:** CRITICAL | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `frontend/packages/api/index.ts:5-51, 537-690, 608`
- **Explanation:** Nine document-request methods reference unimported `BackendDocumentRequestCreate`, `BackendDocumentRequestResponse`, `BackendDocumentSubmissionResponse`, `BackendSubmittedDocumentResponse`, `BackendDocumentReviewRequest`, `DocumentReviewInput`, `DocumentRequest`, and `adaptDocumentRequest`. Separately, `downloadSubmittedDocumentFile` (line 608) calls raw `fetch(url, { headers })`, bypassing `this.request()` timeout (`AbortController`), `onUnauthorized`, and standardized `ApiError` handling.
- **Recommended Resolution:** Restore imports/exports and route file downloads through a timeout/error-aware helper.

### FE-04 — Duplicate `AdaptedSectorRisk` Interface & Missing `adaptDocumentRequest`
- **Severity:** CRITICAL | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `frontend/packages/api/adapters.ts:680-687, 715-723`
- **Explanation:** `export interface AdaptedSectorRisk` is declared twice (without `displayName` at 680–687, with `displayName` at 715–723), and `adaptDocumentRequest` / `adaptSubmittedDocument` were dropped by `-X theirs`.
- **Recommended Resolution:** Remove duplicate interface and restore document adapters.

### FE-05 — Broken Admin Application Detail Page (`Clock` Dupe, Undefined Symbols, Double `createReview`)
- **Severity:** CRITICAL | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `frontend/apps/web/app/admin/applications/[id]/page.tsx:20, 26, 45, 58, 103-104, 153, 172, 186, 311, 417-482`
- **Explanation:**
  - `Clock` imported twice from `lucide-react` (lines 20, 26).
  - Imports nonexistent `adaptDocumentRequest` (line 45) and uses `DocumentType`, `DocumentRequest`, `AllowedFileType` without importing them.
  - Inside `handleSaveReview` (lines 417–482), references undefined `reviewerId` (line 434) and `reviewPayload` (lines 474, 481), **and calls `api.createReview()` TWICE** (line 433 and line 481) for a single submit action.
  - Uses native `alert()` for document download/replacement errors (lines 153, 172, 186).
- **Recommended Resolution:** Deduplicate `Clock`, restore imports, merge `handleSaveReview` into a single `api.createReview(id, reviewPayload)` using `user?.id`, and replace `alert()` with inline/toast errors.

### FE-06 — Broken User Application Detail Page (Undeclared State & Handlers)
- **Severity:** CRITICAL | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `frontend/apps/web/app/user/applications/[id]/page.tsx:39, 46, 49-50, 142, 745-1034`
- **Explanation:** Imports nonexistent `adaptDocumentRequest` and document types. Calls `setDocumentRequests(docReqs)` (line 142) without declaring state. JSX (lines 745–1034) references undeclared `documentRequests`, `selectedFiles`, `uploadErrors`, `handleFileChange`, `formatFileSize`, `handleRemoveFile`, `handleSubmitDocument`, and `isSubmitting`.
- **Recommended Resolution:** Restore document upload state and handler functions from `44de28a` alongside term-editing state from `main`.

### FE-07 — Email-Substring Heuristic for Student Navigation
- **Severity:** MEDIUM | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `frontend/apps/web/components/layout/MobileNav.tsx:27`, `Sidebar.tsx:73, 100`
- **Explanation:** `const isStudent = !isReviewer && Boolean(user?.email?.toLowerCase().includes('student'));`. Any gig worker with `student` in their email gets student nav; any student without `student` in their email gets gig-worker nav.
- **Recommended Resolution:** Drive navigation strictly from the persisted `applicant_profile.segment` field.

### FE-08 — Missing `onUnauthorized` Hook on API Singleton & No Middleware
- **Severity:** MEDIUM | **Confidence:** CONFIRMED | **Status:** PARTIALLY_IMPLEMENTED
- **Location:** `frontend/apps/web/components/auth/AuthContext.tsx:169-196, 280-287`
- **Explanation:** `AuthContext` only validates tokens on initial mount; mid-session 401s do not trigger logout/redirect because `onUnauthorized` is never registered. Role-mismatch message (lines 280–287) only differentiates `'reviewer'` vs `'applicant'`, mislabeling `'admin'` mismatches. No Next.js `middleware.ts` exists.
- **Recommended Resolution:** Wire `api.setOnUnauthorized(...)` in `AuthContext` and handle `admin` role messaging explicitly.

### FE-09 — Packaging, Unused Deps & Non-Runnable Mobile Prototype
- **Severity:** INFORMATIONAL | **Confidence:** CONFIRMED | **Status:** DOCUMENTED_ONLY
- **Locations:** `frontend/apps/web/package.json`, `frontend/apps/web/tsconfig.json:26`, `frontend/apps/web/next.config.ts`, `frontend/apps/mobile/app/index.tsx`
- **Details:**
  - `@parakh/api` missing from `apps/web/package.json` `dependencies` (only resolved via `tsconfig.json` `paths`).
  - `apps/web/package.json` lacks a `typecheck` script (root `npm run typecheck --workspaces --if-present` silently skips it).
  - `@tanstack/react-query` mounted in `app/providers.tsx` but `useQuery`/`useMutation` unused everywhere; `shadcn` CLI in runtime `dependencies`; `zod` unused directly in `apps/web`.
  - `next.config.ts` is empty `{}` (no security headers, image config, or rewrites).
  - `frontend/apps/mobile/` lacks `package.json`, `app.json`, and `tsconfig.json`; single hardcoded mock screen with legacy `PARAKH` branding and dead CTA/nav handlers.
  - Unreferenced mock files remain: `data/mock/admin.ts`, `data/mock/user.ts`, `lib/demo/canonicalDemoData.ts`.

---

## 6. Backend API and Business Logic Findings

### BE-01 — Broken `app.models` Exports Crashing Alembic
- **Severity:** CRITICAL | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `backend/app/models/__init__.py` (missing exports), `backend/alembic/env.py:7-20`
- **Evidence:** `pytest tests/test_migrations.py` fails with:
  `ImportError: cannot import name 'DocumentRequest' from 'app.models' (/home/mandar/Desktop/mandar/Hackathons/PARAKH/backend/./app/models/__init__.py)`
- **Root Cause:** `-X theirs` merge in `7b10ef2` dropped `DocumentRequest`, `DocumentType`, `AllowedFileType`, `DocumentRequestStatus`, and `SubmittedDocument` from `app/models/__init__.py`.
- **Recommended Resolution:** Restore all 5 imports and `__all__` entries alongside `ConsentPreference` and student models.

### BE-02 — Shadowed Route `/document-requests/pending-check` + `TypeError`
- **Severity:** HIGH | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `backend/app/api/v1/document_requests.py:69, 241, 254-259`, `backend/app/api/deps.py:233-238`
- **Explanation:**
  1. `GET /applications/{application_id}/document-requests/{request_id}` (`request_id: UUID`, line 69) is registered **before** `GET /applications/{application_id}/document-requests/pending-check` (line 241), so every `/pending-check` request returns HTTP **422**.
  2. Even if reordered, line 254 passes `app_repo=doc_service.app_repo` to `check_application_ownership(db, application_id, current_user, allow_reviewers=False)`, raising `TypeError: check_application_ownership() got an unexpected keyword argument 'app_repo'` (HTTP **500**).
- **Recommended Resolution:** Declare `/pending-check` above `/{request_id}` and remove the invalid `app_repo=` keyword argument.

### BE-03 — `AssessmentService` Fallback to Inactive Model & Dead Attribute Check
- **Severity:** MEDIUM | **Confidence:** CONFIRMED | **Status:** PARTIALLY_IMPLEMENTED
- **Location:** `backend/app/services/assessment.py:269-275, 394`
- **Explanation:** When no active `ModelVersion` exists, falls back to `mvs[0]` (possibly inactive/deprecated). Line 394 checks `hasattr(result, "is_insufficient_evidence") and result.is_insufficient_evidence`, but `AssessmentResult` (`schemas.py:231-315`) has no such attribute (it lives inside `explanation`).
- **Recommended Resolution:** Fail explicitly if no active `ModelVersion` exists and check `result.risk_level == RiskLevel.INSUFFICIENT` (or `explanation.get("is_insufficient_evidence")`).

### BE-04 — Risk Tier Cutoff Inconsistency Across Engines
- **Severity:** MEDIUM | **Confidence:** CONFIRMED | **Status:** PARTIALLY_IMPLEMENTED
- **Location:** `src/ml/inference/output_formatter.py:177-186` vs `backend/app/assessment/ml_engine.py:182-187` and `mock.py:84-89`
- **Explanation:** `OutputFormatter._map_risk_tier()` uses probability cutoffs `0.20` (score `740`) and `0.45` (score `602`), while `MLAssessmentEngine` fallback and `MockAssessmentEngine` use score cutoffs `>= 700` / `>= 550`. Also, `MockAssessmentEngine._build_insufficient_evidence_result()` (`mock.py:185`) sets `risk_probability=Decimal("0.5000")` for `INSUFFICIENT` instead of `None`.
- **Recommended Resolution:** Centralize risk-tier thresholds and set `risk_probability=None` for `INSUFFICIENT` everywhere.

### BE-05 — Minor RBAC Gaps on Create/Read Endpoints
- **Severity:** LOW | **Confidence:** CONFIRMED | **Status:** PARTIALLY_IMPLEMENTED
- **Location:** `backend/app/api/v1/applicants.py:35-42`, `applications.py:66-75`, `model_versions.py:41-93`
- **Explanation:** `POST /api/v1/applicants` and `POST /api/v1/applications` only restrict `APPLICANT` from acting on behalf of other users (`REVIEWER` is not blocked). `GET /api/v1/model-versions*` is readable by `APPLICANT` without role restriction.
- **Recommended Resolution:** Explicitly restrict `REVIEWER` on applicant/application creation and decide whether `model-versions` should require `REVIEWER`/`ADMIN`.

---

## 7. Student Assessment Engine Findings

Verified compliant (`credora-student-deterministic v1.2.0`):
- `risk_probability=None` explicitly uncalibrated (`student_engine.py:886`).
- `REJECTED` records excluded via `is_evidence_eligible` (`student_engine.py:84-90`).
- `ONE_TIME` funding/expenses return `Decimal("0.00")` from `normalize_to_monthly` (`student_engine.py:111-119`).
- Exact 90-day liquidity freshness boundary (`90` → `FRESH`, `91` → `STALE`, future → `FUTURE_DATED`, `None` → `MISSING_DATE`) (`student_engine.py:93-108`).
- Material-field edit resets `verification_status` to `UNVERIFIED` and downgrades `INDEPENDENTLY_VERIFIED` provenance (`services/student.py:56-89, 180-206`).
- Applicants cannot submit `INDEPENDENTLY_VERIFIED` provenance (`services/student.py:161-172`).

### ST-01 — `ONE_TIME` and Inactive/Ended/Future Funding Records Pollute `avg_prov` & Score
- **Severity:** MEDIUM | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `backend/app/assessment/student_engine.py:242-250, 291-298, 454-461, 490-493, 717-719`
- **Explanation:** Both funding and expense records are appended to `eligible_records` **before** filtering out `ONE_TIME` or inactive/ended/future-dated funding. `eligible_records` drives `avg_prov` → `evidence_completeness_score` → `quality_component` → final index score.
- **Recommended Resolution:** Append to `eligible_records` only after passing frequency and active-date checks.

### ST-02 — `₹0.00` Recurring Expenses Pass the Sufficiency Gate
- **Severity:** MEDIUM | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `backend/app/models/student.py:201`, `schemas/student.py:132, 146`, `student_engine.py:300-304`
- **Explanation:** Unlike funding (`if monthly <= 0: continue` at line 253), expenses have no `monthly <= 0` guard and allow `amount >= 0`. A single `₹0.00` recurring expense satisfies `has_recurring_expenses = True` (promoting from `INSUFFICIENT_EVIDENCE` to `LIMITED_EVIDENCE`) and can even verify the expense category.
- **Recommended Resolution:** Add `if monthly <= 0: continue` in expense aggregation or require `amount > 0` for recurring expenses.

### ST-03 — Unredacted `reviewer_notes` Returned on Student `PATCH` Endpoints
- **Severity:** MEDIUM | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `backend/app/api/v1/students.py:243, 344, 445`, `services/student.py:191-206`
- **Explanation:** `GET` endpoints redact `reviewer_notes = None` for `APPLICANT`, but `PATCH /students/funding/{id}`, `/expenses/{id}`, and `/liquidity/{id}` return `Student*RecordResponse.model_validate(updated)` unredacted. `_invalidate_verification` also fails to clear `record.reviewer_notes`.
- **Recommended Resolution:** Apply the same role-based redaction helper on `PATCH` responses and clear stale notes on invalidation.

### ST-04 — Missing Upper Bound on Student Monetary Fields
- **Severity:** LOW | **Confidence:** CONFIRMED | **Status:** PARTIALLY_IMPLEMENTED
- **Location:** `backend/app/schemas/student.py:70, 96, 132, 146, 171, 184`
- **Explanation:** No `le` / `max_digits` validation matching DB `Numeric(12, 2)` (max `9,999,999,999.99`). Extreme values cause DB overflow (`500`) instead of `422`.

### ST-05 — Unused `settings.MAX_LIQUIDITY_EVIDENCE_AGE_DAYS`
- **Severity:** LOW | **Confidence:** CONFIRMED | **Status:** PARTIALLY_IMPLEMENTED
- **Location:** `backend/app/core/config.py:87`, `backend/app/services/student.py:658, 676`
- **Explanation:** `compute_student_financial_summary()` is called without passing `settings.MAX_LIQUIDITY_EVIDENCE_AGE_DAYS`, ignoring env overrides.

### ST-06 — Server-Local `date.today()` vs UTC Timestamp
- **Severity:** LOW | **Confidence:** HIGH_CONFIDENCE | **Status:** PARTIALLY_IMPLEMENTED
- **Location:** `backend/app/assessment/student_engine.py:160, 210, 560-561`
- **Explanation:** Uses local `date.today()` for freshness/active checks while recording `datetime.now(timezone.utc).isoformat()`, risking a 1-day boundary mismatch near midnight UTC.

### ST-07 — Missing Audit Events on Student 403 Ownership Denials
- **Severity:** LOW | **Confidence:** CONFIRMED | **Status:** NOT_IMPLEMENTED
- **Location:** `backend/app/api/v1/students.py:43-63`
- **Explanation:** `_assert_student_owner_or_staff` raises HTTP 403 without writing `OWNERSHIP_VIOLATION` / `ACCESS_DENIED` audit logs (unlike `deps.py`).

### ST-08 — Provenance Overwritten on Verify
- **Severity:** INFORMATIONAL | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_AND_VERIFIED
- **Location:** `backend/app/services/student.py:221-222`, `student_engine.py:458-459`
- **Explanation:** Verifying a record overwrites `evidence_provenance` with `INDEPENDENTLY_VERIFIED`, erasing the original upload/declaration source. Consider keeping provenance immutable and relying strictly on `verification_status`.

---

## 8. Gig Worker ML Pipeline Findings

Verified compliant:
- **Exact 64-column parity:** `FINAL_MODEL.json` (6 raw + 40 telemetry + 9 `feat_eng_*` → 64), `credit_risk_preprocessor.joblib`, `volatility_aware_risk_model.joblib`, and metadata JSON match in exact order and set equality.
- **Sufficiency gate:** `InputValidator.check_data_sufficiency()` (`input_validator.py:217-278`) enforces `observed_days >= 30`, `payout_count >= 4`, `group_count >= 2`; failure routes to `OutputFormatter.format_insufficient()` (`risk_tier="INSUFFICIENT"`, `score=None`, `risk_probability=None`).
- **No silent mock fallback:** `create_assessment_engine()` (`factory.py:34-46`) and `MLModelAdapter.predict()` raise errors rather than falling back to `MockAssessmentEngine`.

### ML-01 — `compute_global_shap()` Skips `FeatureEngineer.transform()`
- **Severity:** CRITICAL | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `backend/app/services/model_version.py:485-491`, `src/ml/data/preprocessing.py:273-275`
- **Evidence:** `data/synthetic/synthetic_credit_applications.parquet` has `12000` rows, `52` columns, and **`0` `feat_eng_*` columns**. Calling `preprocessor.transform(df)` directly triggers `self.fitted_medians_[col]` fallback for all 9 volatility-aware interaction features.
- **Impact:** All 9 `feat_eng_*` features are frozen to constant training medians across every row, corrupting global TreeSHAP rankings and explanations.
- **Recommended Resolution:** Run `FeatureEngineer().transform(df)` before `preprocessor.transform(df)` in `compute_global_shap()`.

### ML-02 — Unsorted Telemetry Corrupts Time-Order Features
- **Severity:** HIGH | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `backend/app/assessment/pipeline.py:302-345` (vs sorted logic at `110-113, 136-139`)
- **Explanation:** `valid_payouts` and `valid_shifts`/`daily_events` are not sorted chronologically before computing trend slope, momentum, consecutive drops, recovery metrics, max drawdown, and max idle streak.
- **Recommended Resolution:** Sort payouts by timestamp and shifts by date ascending before feature extraction.

### ML-03 — No Deduplication or Outlier/Non-Finite Guard on Telemetry Events
- **Severity:** HIGH | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `backend/app/assessment/pipeline.py:302-345`
- **Explanation:** Duplicate payout/shift events inflate `payout_count` (potentially bypassing the `>= 4` sufficiency gate) and skew mean/median/CV/trend. `float(p.get("net_amount", 0.0))` accepts `NaN`, `Inf`, and negative values.
- **Recommended Resolution:** Deduplicate by `(timestamp/date, event_id/amount)` and reject non-finite or negative payout amounts.

### ML-04 — Unpinned ML Dependencies & Sklearn Artifact Drift (`1.9.1` vs `1.6.1`)
- **Severity:** HIGH | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `backend/requirements.txt:14-19`, `requirements-ml.txt:2-11`
- **Evidence:** Running `pytest tests/ml/test_phase8_model_validation.py::test_predicted_probabilities_bounded` locally (sklearn `1.6.1`) **FAILS** with:
  `AttributeError: 'LogisticRegression' object has no attribute 'multi_class'`
  alongside `InconsistentVersionWarning` on `RobustScaler`, `OneHotEncoder`, `LabelEncoder`, and `LogisticRegression` (pickled with `1.9.1`).
- **Recommended Resolution:** Pin exact `scikit-learn`, `lightgbm`, `shap`, `joblib`, `pandas`, `pyarrow` versions in both requirements files matching the artifact build environment (or regenerate artifacts in the pinned environment).

### ML-05 — Optimistic Defaults for Missing Non-Sufficiency Features
- **Severity:** MEDIUM | **Confidence:** CONFIRMED | **Status:** PARTIALLY_IMPLEMENTED
- **Location:** `backend/app/assessment/ml_model_adapter.py:160-162, 180, 191, 213, 227-234, 273-305`, `pipeline.py:476-479, 495-496, 517-519`
- **Explanation:** Missing optional signals receive optimistic constants (`platform_rating=4.50`, `cancellation_rate=0.03`, `trips=500.0`, `utility_on_time=0.90`, `repay_reliability=0.95`, `median_income=7000.0`, etc.) instead of `NaN` so the preprocessor can apply fitted medians + missingness indicators. Invalid `loan_tenure_months` silently coerce to `{6, 9, 12}`.
- **Recommended Resolution:** Pass `NaN` for truly missing optional signals and validate `loan_tenure_months` explicitly.

### ML-06 — Truthy `or` Drops Legitimate `0.0` Values
- **Severity:** MEDIUM | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `backend/app/assessment/pipeline.py:385, 391-426, 511`
- **Explanation:** Expressions like `existing_obligation or existing_monthly_debt` and `payment_reliability or payment_regularity` treat `0.0` as falsy and substitute the fallback field.
- **Recommended Resolution:** Use explicit `if val is not None` checks.

### ML-07 — Timezone Offset Truncation & Unclamped `explicit_observed_days`
- **Severity:** MEDIUM | **Confidence:** CONFIRMED | **Status:** PARTIALLY_IMPLEMENTED
- **Location:** `backend/app/assessment/pipeline.py:72-87, 299, 320-335, 641-642`
- **Explanation:** `_parse_date` calls `.date()` without converting aware ISO timestamps to UTC before cutoff checks. `explicit_observed_days` skips `max(0, min(90, ...))` clamping.
- **Recommended Resolution:** Convert aware datetimes to UTC before `.date()` and clamp `explicit_observed_days`.

### ML-08 — `model_version.py` Non-Existent Config, Ignored Override & Mislabelled Audit Action
- **Severity:** MEDIUM | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `backend/app/services/model_version.py:97-98, 211-212, 359-360, 409-412, 466-471, 578, 603-604`
- **Explanation:** Reads non-existent `settings.ML_MODEL_PATH`; hardcodes `credit_risk_preprocessor.joblib` ignoring `settings.ML_PREPROCESSOR_PATH`; logs `MODEL_FAIRNESS_EVALUATED` for global SHAP; swallows audit failures with bare `except Exception: pass`.

### ML-09 — `optional_candidates` Off-by-One (17 vs 18) & `utilization` Clipping
- **Severity:** LOW | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `backend/app/assessment/pipeline.py:537-556` vs `src/data/synthetic/feature_derivation.py:411`; `ml_model_adapter.py:496`
- **Explanation:** `pipeline.py` passes 17 items to `calculate_missing_ratio()` (omitting `loan_purpose`), while `feature_derivation.py` divides by `18.0`. `ml_model_adapter.py:496` clips `total_dti` (range `[0, 20]`) to `[0, 1]` as a proxy for `utilization`.

---

## 9. Database and Persistence Findings

### DB-01 — Forked Alembic Migration Graph (2 Heads)
- **Severity:** CRITICAL | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `backend/alembic/versions/`
- **Evidence:** After `b7c1e9a24d03`:
  - **Head A (`44de28a`):** `c5e3f8a12d04` → `d6f4a9b23e05` → `e7f5b0c34d16`
  - **Head B (`origin/main`):** `c8d1e2f3a4b5` → `d9e2f3a4b5c6` → `e0f1a2b3c4d5` → `f1a2b3c4d5e6`
- **Impact:** `alembic upgrade head` fails with multiple head revisions error.
- **Recommended Resolution:** Create an Alembic merge migration (`alembic merge -m "merge_document_and_student_heads" e7f5b0c34d16 f1a2b3c4d5e6`) and verify clean upgrade/downgrade in a disposable PostgreSQL 16 DB.

### DB-02 — Contradictory ORM Cascade vs DB `ON DELETE SET NULL`
- **Severity:** MEDIUM | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `backend/app/models/operational_alert.py:75-80`, `backend/app/models/application.py:105-109`
- **Explanation:** FK specifies `nullable=True, ondelete="SET NULL"`, while `Application.operational_alerts` sets `cascade="all, delete-orphan"`. Deleting an application via ORM destroys its operational alert history instead of nulling `application_id`.

### DB-03 — SQLAlchemy `viewonly` Relationship Mismatch
- **Severity:** LOW | **Confidence:** CONFIRMED | **Status:** PARTIALLY_IMPLEMENTED
- **Location:** `backend/app/models/document_request.py:103-115`, `backend/app/models/submitted_document.py:67-70`
- **Explanation:** `SubmittedDocument.document_request` declares `back_populates="submitted_document"`, which is `viewonly=True` instead of the writable collection `submitted_documents`.

### DB-04 — Orphaned Consent Rows Allowed
- **Severity:** LOW | **Confidence:** HIGH_CONFIDENCE | **Status:** PARTIALLY_IMPLEMENTED
- **Location:** `backend/app/models/consent.py:33-44`
- **Explanation:** Both `application_id` and `applicant_profile_id` are `nullable=True` with no `CheckConstraint` requiring at least one non-null owner.

### DB-05 — Redundant Unique Index in `f1a2b3c4d5e6`
- **Severity:** INFORMATIONAL | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_AND_VERIFIED
- **Location:** `backend/alembic/versions/f1a2b3c4d5e6_add_student_segment_and_financial_models.py:79-86`
- **Explanation:** `student_profiles` defines both `UniqueConstraint("applicant_profile_id")` and `unique=True` index `ix_student_profiles_applicant_profile_id`.

---

## 10. Authentication, Authorization and Security Findings

### SEC-01 — `.env.example` Crashes Production Startup & Entrypoint Resets Demo Passwords
- **Severity:** HIGH | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `.env.example:7-14, 23`, `docker-compose.yml:9, 35-36, 41`, `backend/docker-entrypoint.sh:52-110`
- **Explanation:** `.env.example` sets `APP_ENV=production` together with weak default `SECRET_KEY` and `parakh:parakh_password@` DB URL, which `config.py:96-114` rejects at startup. Meanwhile `docker-compose.yml` defaults `APP_ENV=development`, silently bypassing those guards. Worse, `docker-entrypoint.sh` unconditionally seeds hardcoded privileged accounts and **resets** `arjun.verma@example.com` and `reviewer@parakh.internal` passwords on every container restart regardless of `APP_ENV`.
- **Recommended Resolution:** Gate demo seeding strictly on `APP_ENV=development`, never reset passwords in entrypoint, and ship placeholder values in `.env.example` that clearly require replacement.

### SEC-02 — Stale-JWT Admin Privilege Escalation on `POST /api/v1/users`
- **Severity:** MEDIUM | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `backend/app/api/v1/users.py:30-43`, `backend/app/core/config.py:82`
- **Explanation:** Checks `payload.get("role") == UserRole.ADMIN.value` directly from the decoded JWT without querying DB `is_active` or current role. With 24-hour expiry and no revocation list, a deactivated/demoted admin can create new `ADMIN`/`REVIEWER` accounts until token expiry.
- **Recommended Resolution:** Reuse `get_current_active_user` / DB lookup when privileged role creation is requested.

### SEC-03 — Upload RAM Buffering DoS & `Content-Disposition` Header Interpolation
- **Severity:** MEDIUM | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `backend/app/api/v1/document_requests.py:113, 179-182`
- **Explanation:** `await file.read()` reads the full body into RAM before checking `MAX_UPLOAD_SIZE_BYTES` (10 MB). On download, `submitted_doc.original_filename` is interpolated raw into `Content-Disposition` without stripping quotes/CRLF.
- **Recommended Resolution:** Stream-read with a byte cap (`10 MB + 1`) and sanitize/RFC-5987-encode `Content-Disposition` filenames.

### SEC-04 — Hardcoded Localhost CORS, Always-On OpenAPI Docs & No Login Rate Limiting
- **Severity:** LOW | **Confidence:** CONFIRMED | **Status:** PARTIALLY_IMPLEMENTED
- **Location:** `backend/app/main.py:12-14, 18-29`, `backend/app/api/v1/auth.py`
- **Explanation:** `allow_origins` is hardcoded to `localhost`/`127.0.0.1` ports `3000`/`3001` (blocks Vercel frontend `https://credora-sable-zeta.vercel.app/` unless proxied/overridden). `/docs`, `/redoc`, `/openapi.json` remain active in production. No brute-force/rate limiting on `/auth/login`.

---

## 11. DPDP and Privacy Findings

### DPDP-01 — Consent Enforcement Bypass & Default-Off
- **Severity:** HIGH | **Confidence:** CONFIRMED | **Status:** IMPLEMENTED_BUT_BROKEN
- **Location:** `backend/app/api/v1/assessments.py:34-53`, `backend/app/api/v1/financial_signals.py:48`
- **Explanation:**
  - `POST /api/v1/applications/{application_id}/assess`:
    `check_consent = True if enforce_consent is None and require_consent is None else bool(enforce_consent or require_consent)`
    Any caller (including `APPLICANT`) can bypass DPDP consent enforcement by appending `?enforce_consent=false`.
  - `POST /api/v1/applications/{application_id}/financial-signals`:
    `check_consent = bool(enforce_consent or require_consent)`
    Consent enforcement defaults to **`False`**.
- **Impact:** Directly undermines technical enforcement of DPDP consent gating prior to financial ingestion and credit scoring.
- **Recommended Resolution:** Remove caller-controlled consent bypass query parameters in production endpoints and default `enforce_consent=True` on both ingestion and assessment.

### Other Privacy Observations
- **Verified clean controls:** Passwords excluded from responses; `storage.py` enforces UUID directory isolation and `os.path.commonpath` traversal checks; `consents.py` enforces ownership on DPDP preference CRUD.
- **Legal vs technical note:** Existence of consent tables/UI does not constitute statutory DPDP compliance without mandatory server-side enforcement (DPDP-01), documented data-retention/erasure jobs, and verified revocation propagation.

---

## 12. End-to-End Workflow Verification

| Workflow | Status | Verified / Blocked Breakpoint |
| :--- | :--- | :--- |
| **Student applicant journey** | **PARTIALLY_VERIFIED** | Backend engine & service logic pass `test_student_workflow.py`. Blocked E2E by frontend merge compile errors (`user/applications/[id]/page.tsx`), Alembic 2-head fork, and `PATCH` `reviewer_notes` leak. |
| **Gig worker applicant journey** | **PARTIALLY_VERIFIED** | ML pipeline, 64-col parity, sufficiency gate, and TreeSHAP persistence verified via pytest. Blocked E2E by unsorted/undeduplicated telemetry, DPDP consent bypass, and frontend compile errors. |
| **Reviewer journey** | **IMPLEMENTED_BUT_BROKEN** | Backend review/analytics/audit RBAC verified cleanly. Blocked by `admin/applications/[id]/page.tsx` undefined `reviewerId`/`reviewPayload` and double `createReview()` call, plus shadowed `/pending-check` route. |
| **Administrator journey** | **PARTIALLY_VERIFIED** | Backend routes (`analytics.py`, `audit.py`, `operational_alerts.py`, `model_versions.py`) properly gated. Global SHAP insights corrupted by `ML-01` (missing `FeatureEngineer.transform()`). |

---

## 13. Deployment and Integration Findings

- **OPS-01 — `docker-compose.yml` Missing Explicit `UPLOAD_DIR` & Root Containers** (**MEDIUM**, `docker-compose.yml:32-41`, `backend/Dockerfile:31`, `frontend/Dockerfile:37`): `uploads_data:/data/documents` is mounted without explicit `UPLOAD_DIR` env var (only works due to `config.py:117` default). `backend/Dockerfile` copies `data/` into the production image and runs as `root`. `frontend/Dockerfile` copies the full `/app` builder tree into runner.
- **OPS-02 — CI Covers Only `tests/test_student_workflow.py`** (**HIGH**, `.github/workflows/backend-ci.yml:25-28`): Zero CI coverage for `tests/ml/`, `tests/data/`, `tests/benchmarks/`, legacy backend tests, or frontend `tsc`/build. This allowed the `7b10ef2` merge regressions and `ML-01` to pass unnoticed.
- **OPS-03 — No `vercel.json` & Hardcoded Backend CORS** (**LOW**, repo root / `backend/app/main.py:18-29`): Live Vercel URL (`https://credora-sable-zeta.vercel.app/`) cannot be verified from this offline sandbox; backend CORS does not include the Vercel origin or read an env variable.

---

## 14. Performance and Scalability Findings

- **Upload memory buffering (SEC-03):** Unbounded `await file.read()` on document uploads can exhaust backend RAM under large or concurrent uploads.
- **Unused `@tanstack/react-query`:** Mounted globally in `providers.tsx` without any `useQuery`/`useMutation` usage, forfeiting caching, deduplication, and background refetching.
- **Synchronous global SHAP computation:** `compute_global_shap()` computes TreeSHAP synchronously in the request handler against the synthetic dataset rather than a background worker.
- **Missing login rate limiting:** No request throttling on `/api/v1/auth/login`.
- **Docker image bloat:** `backend/Dockerfile` copies full `data/` directory; `frontend/Dockerfile` copies full builder tree.

---

## 15. Test Execution and Coverage Analysis

| Suite | Exact Command | Result | Details |
| :--- | :--- | :--- | :--- |
| **ML, Data & Benchmarks (full)** | `python3 -m pytest tests/ml tests/data tests/benchmarks -q --tb=short` | **Collection Error (1)** | `tests/benchmarks/test_impact_benchmark.py` failed to import `seaborn` (environmental — declared in `requirements-ml.txt`, missing in local Python 3.9). |
| **ML, Data & Metrics (excl. seaborn)** | `python3 -m pytest tests/ml tests/data tests/benchmarks/test_benchmark_metrics.py -q --tb=short` | **299 passed, 1 failed, 95 warnings** (30.95s) | **Failure:** `tests/ml/test_phase8_model_validation.py::test_predicted_probabilities_bounded` → `AttributeError: 'LogisticRegression' object has no attribute 'multi_class'` (sklearn `1.9.1` artifact vs `1.6.1` runtime). |
| **Backend (full)** | `cd backend && python3 -m pytest -q --tb=short` | **24 Collection Errors** | All 24 import `app.main` → `document_requests.py` → `RuntimeError: Form data requires "python-multipart"` (environmental — declared in `backend/requirements.txt`, missing in local Python 3.9). |
| **Backend (13 isolated modules)** | `cd backend && python3 -m pytest tests/test_assessment_engine.py ... tests/test_student_workflow.py -q --tb=short` | **144 passed, 7 skipped, 2 failed, 21 warnings** (13.64s) | **Failures (code defects):** `tests/test_migrations.py::test_initial_migration_script_registered` and `test_offline_sql_generation` → `ImportError: cannot import name 'DocumentRequest' from 'app.models'`. |
| **Frontend Typecheck / Build** | *(not run)* | **BLOCKED_BY_ENVIRONMENT** | `frontend/node_modules` absent and npm offline (`ENOTFOUND`). Verified 6 compile-breaking files statically. |

---

## 16. Unresolved Edge Cases

| Edge Case | Trigger | Expected | Actual | Repro Test? |
| :--- | :--- | :--- | :--- | :---: |
| `₹0.00` recurring expense | Submit student recurring expense with `amount=0` | Remain `INSUFFICIENT_EVIDENCE` | Promotes to `LIMITED_EVIDENCE` & can verify category (`ST-02`) | No |
| `ONE_TIME` / inactive funding in `avg_prov` | Add `ONE_TIME` or ended funding record | Excluded from score | Included in `eligible_records` → shifts score (`ST-01`) | No |
| Out-of-order telemetry | Send payout/shift list in reverse chronological order | Sorted before feature math | Corrupts trend, drawdown, recovery, idle streak (`ML-02`) | No |
| Duplicate telemetry payouts | Repeat identical payout events 4x | Deduplicated before sufficiency gate | Inflates `payout_count` past `>= 4` (`ML-03`) | No |
| `NaN` / `Inf` / negative payout | Send malformed `net_amount` | Rejected with 400/422 | Propagates into feature math (`ML-03`) | No |
| Zero legitimate `existing_obligation` | Set `existing_obligation=0.0` alongside fallback | Keep `0.0` | Falls through via truthy `or` (`ML-06`) | No |
| Timezone shift near midnight UTC | Send aware ISO timestamp crossing UTC date boundary | UTC-normalized cutoff comparison | Truncated via `.date()` (`ML-07`) | No |
| Caller sends `explicit_observed_days=-5` or `120` | Pass out-of-range value | Clamped `[0, 90]` or rejected | Unclamped (`ML-07`) | No |
| Extreme student monetary amount | Submit `amount >= 1e10` | HTTP 422 validation error | DB `Numeric(12, 2)` overflow → 500 (`ST-04`) | No |
| Deactivated admin uses old JWT | Revoke/demote admin with active 24h token | HTTP 401/403 on `POST /users` | Allowed until JWT expires (`SEC-02`) | No |
| Student edits verified record | `PATCH` material field on verified record | `reviewer_notes` redacted & cleared | Returned unredacted to `APPLICANT` (`ST-03`) | No |
| Applicant calls `/assess?enforce_consent=false` | Append query flag | Ignored / HTTP 403 | Bypasses DPDP consent check (`DPDP-01`) | No |
| Sklearn minor version mismatch | Unpickle `1.9.1` artifact on `1.6.1` | Pinned version / graceful error | `LogisticRegression` crashes with `AttributeError` (`ML-04`) | Yes (`test_phase8_model_validation.py`) |

---

## 17. Documentation and Architecture Discrepancies

- **Outdated `PARAKH` branding:** Legacy `PARAKH` names remain across `README.md`, `backend/README.md`, `src/ml/README.md`, `benchmarks/README.md`, `backend/docs/ML_BOUNDARY.md`, `docs/*.md`, `frontend/apps/web/app/login/page.tsx:52, 361` (`reviewer@parakh.internal`), and `frontend/apps/mobile/app/index.tsx:50, 113, 203`.
- **API greeting mismatch:** `backend/app/main.py:38` returns `"CREDORA API is running"`, while `backend/README.md:458, 460` still documents `"PARAKH API is running"`.
- **`ASSESSMENT_ENGINE` default mismatch:** `README.md:81` states default is `ml`; `backend/app/core/config.py:84` defaults to `"mock"`.
- **Hardcoded developer-machine links:** `src/ml/README.md:59, 89, 99, 100`, `docs/final-ml-data-requirements.md`, and `docs/ml-data-specification.md` contain `file:///home/gnx/Projects/PARAKH/...`.
- **Obsolete model names:** `docs/final-ml-data-requirements.md:570, 627` reference `parakh-risk-engine` / `parakh-volatility-risk-gbm` instead of `volatility-aware-risk-model`.
- **Outdated backend directory docs:** `backend/README.md` omits `ModelVersionService`, `OperationalAlertService`, `StudentService`, `AuditService`, `ConsentPreference`, and student routes.

---

## 18. Consolidated Bug Register

| ID | Severity | Component | Description | Evidence | Resolution |
| :--- | :---: | :--- | :--- | :--- | :--- |
| BE-01 | CRITICAL | Backend / Models | Missing `DocumentRequest`/`SubmittedDocument` exports crash Alembic | `tests/test_migrations.py` (`ImportError`) | Restore exports in `app/models/__init__.py` |
| DB-01 | CRITICAL | Alembic | Forked migration graph (2 heads: `e7f5b0c34d16`, `f1a2b3c4d5e6`) | `grep revision backend/alembic/versions/*.py` | Add Alembic merge migration |
| ML-01 | CRITICAL | ML Governance | `compute_global_shap()` skips `FeatureEngineer.transform()` | `model_version.py:485-491`; parquet has 0 `feat_eng_*` cols | Call `FeatureEngineer().transform(df)` first |
| FE-01 | CRITICAL | `@parakh/types` | Document-request domain types deleted by `-X theirs` merge | `frontend/packages/types/index.ts:232-273` | Restore types from `44de28a` |
| FE-02 | CRITICAL | `@parakh/api/types` | Undefined `BackendDocument*` transport types | `frontend/packages/api/types.ts:302, 311, 401` | Restore transport interfaces |
| FE-03 | CRITICAL | `@parakh/api/index` | Unimported doc types/adapter + raw `fetch` on download | `frontend/packages/api/index.ts:5-51, 537-690, 608` | Restore imports; wrap download helper |
| FE-04 | CRITICAL | `@parakh/api/adapters` | Duplicate `AdaptedSectorRisk` + missing `adaptDocumentRequest` | `frontend/packages/api/adapters.ts:680-687, 715-723` | Deduplicate & restore adapters |
| FE-05 | CRITICAL | Admin Web UI | Duplicate `Clock`, undefined symbols, double `createReview` | `admin/applications/[id]/page.tsx:20, 26, 417-482` | Clean merge; single `createReview` with `user?.id` |
| FE-06 | CRITICAL | User Web UI | Missing `documentRequests` state & upload handlers | `user/applications/[id]/page.tsx:142, 745-1034` | Restore state/handlers from `44de28a` |
| BE-02 | HIGH | Document API | `/pending-check` shadowed by `/{request_id}` + `TypeError` (`app_repo=`) | `document_requests.py:69, 241, 254-259` | Reorder route; remove `app_repo=` |
| DPDP-01 | HIGH | DPDP Consent | `?enforce_consent=false` bypass & default-off on signals | `assessments.py:34-53`, `financial_signals.py:48` | Enforce consent by default; remove bypass |
| ML-02 | HIGH | ML Pipeline | Unsorted telemetry corrupts time-order features | `pipeline.py:302-345` | Sort chronologically before math |
| ML-03 | HIGH | ML Pipeline | No deduplication or NaN/Inf/negative guard on payouts | `pipeline.py:302-345` | Deduplicate & validate payout amounts |
| SEC-01 | HIGH | Config / Docker | `.env.example` fails prod boot; entrypoint resets demo passwords | `.env.example:7-23`, `docker-entrypoint.sh:52-110` | Gate seeding to dev; stop password resets |
| ML-04 | HIGH | Dependencies | Unpinned ML deps cause sklearn `1.9.1` vs `1.6.1` crash | `test_phase8_model_validation.py` (`AttributeError`) | Pin exact versions in requirements files |
| OPS-02 | HIGH | CI | CI runs only `tests/test_student_workflow.py` | `.github/workflows/backend-ci.yml:25-28` | Add full backend, ML, and frontend jobs |
| SEC-02 | MEDIUM | Auth / RBAC | Stale JWT `role` claim trusted on `POST /api/v1/users` | `users.py:30-43` | Query DB for active user/role |
| ST-01 | MEDIUM | Student Engine | `ONE_TIME`/inactive records pollute `avg_prov` & score | `student_engine.py:242-250, 291-298` | Filter before appending to `eligible_records` |
| ST-02 | MEDIUM | Student Engine | `₹0.00` recurring expenses pass sufficiency gate | `student_engine.py:300-304` | Add `if monthly <= 0: continue` |
| ST-03 | MEDIUM | Student API | `PATCH` endpoints leak unredacted `reviewer_notes` | `students.py:243, 344, 445` | Redact for `APPLICANT`; clear on invalidate |
| SEC-03 | MEDIUM | Uploads | Unbounded `await file.read()` + raw `Content-Disposition` | `document_requests.py:113, 179-182` | Stream size cap + safe header encoding |
| DB-02 | MEDIUM | ORM / DB | `operational_alerts` cascade delete conflicts with `SET NULL` | `application.py:105-109`, `operational_alert.py:75-80` | Remove `delete-orphan` cascade |
| FE-07 | MEDIUM | Frontend Nav | `user.email.includes('student')` heuristic | `MobileNav.tsx:27`, `Sidebar.tsx:73, 100` | Use persisted `segment` |
| FE-08 | MEDIUM | Frontend Auth | No `onUnauthorized` hook; wrong admin role error | `AuthContext.tsx:169-196, 280-287` | Register `onUnauthorized`; handle `admin` |
| ML-05 | MEDIUM | ML Adapter | Optimistic defaults for missing optional features | `ml_model_adapter.py:160-305` | Pass `NaN` for missing optional inputs |
| ML-06 | MEDIUM | ML Pipeline | Truthy `or` drops legitimate `0.0` | `pipeline.py:385, 391-426, 511` | Use `is not None` |
| ML-07 | MEDIUM | ML Pipeline | Timezone truncation & unclamped `explicit_observed_days` | `pipeline.py:72-87, 320-335` | Convert to UTC; clamp `[0, 90]` |
| ML-08 | MEDIUM | ML Governance | Wrong `ML_MODEL_PATH`, hardcoded preprocessor, wrong audit action | `model_version.py:409-604` | Fix settings/audit action; log errors |
| BE-04 | MEDIUM | Assessment | Risk tier cutoff mismatch (`0.20/0.45` vs `700/550`) | `output_formatter.py:177-186` vs `mock.py:84-89` | Centralize thresholds |
| BE-03 | MEDIUM | Assessment | `mvs[0]` fallback & dead `is_insufficient_evidence` check | `assessment.py:269-275, 394` | Raise if no active MV; check `risk_level` |
| OPS-01 | MEDIUM | Docker | Missing `UPLOAD_DIR` env; `data/` copied; runs as `root` | `docker-compose.yml:32-41`, `Dockerfile`s | Set `UPLOAD_DIR`; non-root user; slim copy |
| DB-03..04, ST-04..07, BE-05, SEC-04, ML-09 | LOW | Various | See sections 6–10 & 17 (11 low-severity items) | Exact lines cited per section | Address in hardening passes |

---

## 19. Prioritized Remediation Roadmap

- **Phase A — Critical Security & Data Integrity:** Fix `DPDP-01` (mandatory consent enforcement), `SEC-01` (gate demo seeding, remove password resets, fix `.env.example`), `SEC-02` (DB check on `POST /users`), `SEC-03` (bounded upload + safe `Content-Disposition`), `DB-01` (merge Alembic heads), `BE-01` (restore `app.models` exports).
- **Phase B — Core Application Workflow Restoration:** Fix `FE-01` through `FE-06` (restore document-request types/adapters/state, remove `Clock` dupe & double `createReview`), `BE-02` (reorder `/pending-check`, remove `app_repo=`).
- **Phase C — Assessment & ML Correctness:** Fix `ML-01` (`FeatureEngineer` in `compute_global_shap`), `ML-02` (sort telemetry), `ML-03` (dedupe & reject NaN/Inf/neg), `ML-04` (pin ML deps), `ST-01` (`eligible_records` filtering), `ST-02` (`monthly <= 0` expense guard), `ST-03` (`PATCH` `reviewer_notes` redaction), `ML-05`–`ML-09`, `BE-03`, `BE-04`.
- **Phase D — Frontend & Backend Integration:** Fix `FE-07` (segment-based nav), `FE-08` (`onUnauthorized` + admin mismatch msg), `OPS-03` (env-configurable CORS + Vercel config).
- **Phase E — Database & Reliability:** Fix `DB-02` (`operational_alerts` cascade), `DB-03` (`viewonly` back_populates), `DB-04` (consent `CheckConstraint`), `ST-04` (amount upper bound), `ST-05` (`MAX_LIQUIDITY_EVIDENCE_AGE_DAYS`), `ST-06` (UTC dates).
- **Phase F — Performance & Scalability:** Replace raw `fetch` downloads, adopt or remove `@tanstack/react-query`, move global SHAP off request thread, add login rate limiting, harden/slim Docker images (`OPS-01`).
- **Phase G — CI, Documentation & Maintainability:** Expand `.github/workflows/backend-ci.yml` (`OPS-02`) to run full backend, ML, data, and frontend typecheck/build; add `@parakh/api` & `typecheck` script to `apps/web/package.json`; clean up `PARAKH` branding, hardcoded `file:///home/gnx/...` links, obsolete model names, and decide fate of `frontend/apps/mobile`.

---

## 20. Regression Testing Requirements

- **Per-Finding Unit/Integration Tests:**
  - `BE-01` / `DB-01`: `alembic upgrade head` from empty PostgreSQL 16 DB + `test_migrations.py`.
  - `BE-02`: `GET /applications/{id}/document-requests/pending-check` returns `200`, not `422`/`500`.
  - `DPDP-01`: `POST /assess?enforce_consent=false` and `POST /financial-signals` without active consent both return `403`.
  - `SEC-02`: Deactivated/demoted admin JWT rejected on `POST /api/v1/users` with `401`/`403`.
  - `SEC-03`: Upload `>10 MB` rejected before full RAM allocation; filename with `"`/`\r\n` sanitized in `Content-Disposition`.
  - `ML-01`: Verify `compute_global_shap()` populates non-zero SHAP variance across all 9 `feat_eng_*` features.
  - `ML-02` / `ML-03`: Verify shuffled telemetry yields identical features as sorted; duplicate payouts do not bypass `payout_count >= 4`; `NaN`/`Inf`/`-100` rejected.
  - `ML-04`: Re-run `test_predicted_probabilities_bounded` under pinned sklearn version.
  - `ST-01` / `ST-02` / `ST-03`: Verify `ONE_TIME`/ended funding cannot alter score; `₹0.00` recurring expense remains `INSUFFICIENT_EVIDENCE`; `PATCH` responses redact `reviewer_notes` for `APPLICANT`.
  - `FE-01`–`FE-06`: `npm --workspace=web run typecheck` and `npm --workspace=web run build` succeed; verify single `POST /reviews` call on admin submit.
- **End-to-End Tests Needed:** Full browser-driven Playwright/Cypress suites for Student, Gig Worker, Reviewer, and Admin journeys against live Docker PostgreSQL 16.

---

## 21. Final Audit Conclusion

- **Verified Capabilities:** Core `student_engine.py` v1.2.0 policy logic, exact 64-column ML feature/model parity, gig-worker sufficiency gate (`INSUFFICIENT`/`None`), no silent mock fallback, JWT/bcrypt foundation, storage path-traversal protection, and properly gated reviewer/admin API routers.
- **Partially Verified Capabilities:** Backend API route suites (blocked locally by missing `python-multipart`), database migrations (verified structurally + offline import failure, no live PostgreSQL 16 instance).
- **Unverified Capabilities:** Live browser UI interactions, Vercel production frontend ↔ backend connectivity, concurrent DB write behavior, and `test_impact_benchmark.py` (missing `seaborn`).
- **Confirmed Defects:** **44 total** (9 Critical, 7 High, 13 Medium, 11 Low, 4 Informational).
- **Immediate Blockers:** Restore `7b10ef2` merge fallout across 6 frontend files + `backend/app/models/__init__.py`, create Alembic merge migration, and fix `DPDP-01`, `SEC-01`, `BE-02`, and `ML-01` before any deployment or further feature work.

---

## 22. Segment 01 Remediation Addendum — Authentication, Authorization & Security Hardening

**Branch:** `inti-dev`  
**Date:** 2026-12-30  
**Detailed Report:** [SEGMENT_01_SECURITY_REMEDIATION_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/SEGMENT_01_SECURITY_REMEDIATION_REPORT.md)

| Finding ID | Original Severity | Disposition | Resolution Evidence |
| :--- | :---: | :--- | :--- |
| **SEC-01** | HIGH | **FIXED** | `.env.example` switched to `APP_ENV=development` with explicit production warning & `CORS_ORIGINS`; `backend/docker-entrypoint.sh` gates demo seeding to non-production and only resets demo passwords if `RESET_DEMO_PASSWORDS=true`. |
| **SEC-02** | MEDIUM | **FIXED** | `backend/app/api/v1/users.py` now validates active DB user & `UserRole.ADMIN` role before allowing `REVIEWER`/`ADMIN` creation; non-admins blocked from toggling `is_active` on `PATCH /users/{id}`. |
| **SEC-03** | MEDIUM | **FIXED** | `backend/app/api/v1/document_requests.py` streams uploads in 64 KB chunks capped at `MAX_UPLOAD_SIZE_BYTES` (returns 413) and sanitizes `Content-Disposition` filenames against CR/LF/quotes/path separators. |
| **SEC-04** | LOW | **FIXED (PARTIAL)** | `CORS_ORIGINS` env-configurable allowlist (rejects `*` in production), `DEBUG=True` rejected in production, `JWT_ALGORITHM` locked to `HS256`, OpenAPI docs disabled in production by default (`ENABLE_API_DOCS` override). Login rate limiting remains open. |
| **DPDP-01** | HIGH | **FIXED (PROD)** | `assessments.py` and `financial_signals.py` now default `check_consent=True` and reject `?enforce_consent=false` / `?require_consent=false` with HTTP 403 when `APP_ENV=production`. |
| **ST-03** | MEDIUM | **FIXED** | `students.py` redacts `reviewer_notes` for `APPLICANT` on `PATCH /funding/{id}`, `/expenses/{id}`, `/liquidity/{id}`; `StudentService._invalidate_verification()` clears `reviewer_notes = None`. |
| **ST-07** | LOW | **FIXED** | `students.py` records `AuditAction.OWNERSHIP_VIOLATION` / `ACCESS_DENIED` on HTTP 403 in `_assert_student_owner_or_staff`. |
| **BE-05** | LOW | **FIXED (PARTIAL)** | `applicants.py` and `applications.py` block `REVIEWER` from creating profiles/applications for other users. `GET /model-versions*` left readable by authenticated users. |
| **FE-08** | MEDIUM | **FIXED (PARTIAL)** | Added `setOnUnauthorized` to `@parakh/api`, wired global 401 logout/redirect in `AuthContext.tsx`, fixed `ADMIN` role-mismatch error message, added `Secure` cookie flag on HTTPS. Next.js `middleware.ts` remains open. |
| **JWT / bcrypt hardening** | ADDITIONAL | **FIXED** | `security.py` enforces `ALLOWED_JWT_ALGORITHMS = ("HS256",)`, requires `nbf`/`iat`/`exp`/`sub`, blocks reserved-claim overrides in `extra_claims`, and rejects >72-byte UTF-8 passwords in `hash_password`, `verify_password`, `UserCreate`, and `UserUpdate`. |

**Verification:** `69 passed, 8 skipped, 14 warnings` (`test_segment01_security.py`, `test_student_workflow.py`, `test_consent_privacy.py`, `test_services.py`, `test_schemas.py`) + `py_compile` clean on all 12 modified backend Python files. See Segment 01 report for environmental skips (`python-multipart` / `node_modules`).

---

## 23. Segment 02 Remediation Addendum — Database, Migrations & Data Persistence

**Branch:** `inti-dev`  
**Date:** 2026-12-30  
**Detailed Report:** [SEGMENT_02_DATABASE_REMEDIATION_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/SEGMENT_02_DATABASE_REMEDIATION_REPORT.md)

| Finding ID | Original Severity | Disposition | Resolution Evidence |
| :--- | :---: | :--- | :--- |
| **BE-01** | CRITICAL | **FIXED** | Restored `DocumentRequest`, `DocumentType`, `AllowedFileType`, `DocumentRequestStatus`, and `SubmittedDocument` in `backend/app/models/__init__.py`. Verified via `test_migrations.py` and `test_segment02_database.py`. |
| **DB-01** | CRITICAL | **FIXED** | Added Alembic merge migration `a1b2c3d4e5f6` uniting heads `e7f5b0c34d16` and `f1a2b3c4d5e6`, plus follow-up migration `b2c3d4e5f6a7`. `ScriptDirectory.get_heads()` returns single head `['b2c3d4e5f6a7']`; offline SQL DDL emits all 17 tables cleanly. |
| **DB-02** | MEDIUM | **FIXED** | Removed `cascade="all, delete-orphan"` from `Application.operational_alerts` in `backend/app/models/application.py` and enabled `passive_deletes=True` to match DB `ON DELETE SET NULL`. |
| **DB-03** | LOW | **FIXED** | Updated `SubmittedDocument.document_request` `back_populates` from `submitted_document` (`viewonly=True`) to writable `submitted_documents`. |
| **DB-04** | LOW | **FIXED** | Added `check_consent_has_owner` `CheckConstraint` to `Consent` model and Alembic migration `b2c3d4e5f6a7` (non-destructive). |
| **DB-05** | INFORMATIONAL | **NOT_MODIFIED** | Redundant unique index in historical migration `f1a2b3c4d5e6` left intact to avoid rewriting migration history. |
| **BE-03** | MEDIUM | **PARTIALLY_FIXED** | Replaced dead `hasattr(result, "is_insufficient_evidence")` check in `AssessmentService.assess_application()` with `isinstance(result.explanation, dict) and bool(result.explanation.get("is_insufficient_evidence"))`. `mvs[0]` fallback left intact for backward compatibility with single-version fixtures. |
| **Pooling & Lifecycle** | ADDITIONAL | **FIXED** | Added configurable `DB_POOL_SIZE`, `DB_MAX_OVERFLOW`, `DB_POOL_TIMEOUT`, and `DB_POOL_RECYCLE` to `config.py` / `database.py` and FastAPI `lifespan` disposing `engine.dispose()` on shutdown. Updated `alembic/env.py` to import all domain models. |

**Verification:** `112 passed, 11 skipped, 14 warnings in 9.03s` (exact command recorded in Segment 02 report). Live PostgreSQL 16 integration tests were **skipped** due to no running Postgres instance in this sandbox; SQLite was **not** claimed as proof of PostgreSQL correctness.

---

## 24. Segment 03 Remediation Addendum — Backend API & Business Logic

**Branch:** `inti-dev`  
**Date:** 2026-12-30  
**Detailed Report:** [SEGMENT_03_API_BUSINESS_LOGIC_REMEDIATION_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/SEGMENT_03_API_BUSINESS_LOGIC_REMEDIATION_REPORT.md)

| Finding ID | Original Severity | Disposition | Resolution Evidence |
| :--- | :---: | :--- | :--- |
| **BE-02** | HIGH | **VERIFICATION_PENDING** | Moved `GET /applications/{application_id}/document-requests/pending-check` above `/{request_id}` in `backend/app/api/v1/document_requests.py`, removed invalid `app_repo=` kwarg from `check_application_ownership(...)`, and passed `allow_reviewers=True`. Static test passed; live HTTP test pending `python-multipart` (`VERIFY-S03-01`). |
| **ST-04** | LOW | **VERIFIED_RESOLVED** | Added `MAX_MONETARY_AMOUNT = Decimal("9999999999.99")` (`le=`) to all 6 student monetary Pydantic fields matching PostgreSQL `Numeric(12, 2)`. Verified by `test_student_monetary_schemas_enforce_numeric_12_2_upper_bound`. |
| **ST-05** | LOW | **VERIFIED_RESOLVED** | `StudentService.get_financial_summary()` and `get_dossier_by_applicant()` now pass `max_liquidity_age_days=settings.MAX_LIQUIDITY_EVIDENCE_AGE_DAYS`. Verified by `test_student_service_forwards_max_liquidity_age_days_setting`. |
| **BE-04** | MEDIUM | **PARTIALLY_REMEDIATED** | Added `"is_insufficient_evidence": True` to `MockAssessmentEngine._build_insufficient_evidence_result()`. Preserved `risk_probability=Decimal("0.5000")` for backward compatibility with existing `test_mock_assessment_engine.py::test_insufficient_evidence_handling` (asserts `>= 0.0`). Risk-tier cutoffs untouched. |

**API Inventory:** **79** registered v1 routes across 14 routers under `backend/app/api/v1/`.  
**Verification:** `20 passed, 1 skipped, 13 warnings` (`test_segment03_api_business_logic.py` + `test_mock_assessment_engine.py`), and `130 passed, 12 skipped` across the broader isolated backend run (re-run after reverting `mock.py` compat change & fixing test mock).

---

## 25. Segment 04 Remediation Addendum — Student Assessment Engine

**Branch:** `inti-dev`  
**Date:** 2026-12-30  
**Detailed Report:** [SEGMENT_04_STUDENT_ASSESSMENT_REMEDIATION_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/SEGMENT_04_STUDENT_ASSESSMENT_REMEDIATION_REPORT.md)

| Finding ID | Original Severity | Disposition | Resolution Evidence |
| :--- | :---: | :--- | :--- |
| **ST-01** | MEDIUM | **VERIFIED_RESOLVED** | Moved `eligible_records.append(...)` after `ONE_TIME`, active-date, and `monthly <= 0` guards in `backend/app/assessment/student_engine.py`. Verified by `test_st01_one_time_and_inactive_records_do_not_affect_score`. |
| **ST-02** | MEDIUM | **VERIFIED_RESOLVED** | Normalized expense amount and enforced `if monthly <= 0: continue` before incrementing `eligible_recurring_expense_count` or `verified_recurring_expense_count`. Verified by `test_st02_zero_recurring_expense_does_not_pass_sufficiency_gate`. |
| **ST-06** | LOW | **VERIFIED_RESOLVED** | Replaced `date.today()` with `datetime.now(timezone.utc).date()` in `is_funding_record_currently_active()`, `compute_student_financial_summary()`, and `assess_student_profile()` so reference dates match UTC ISO timestamps. |

**Verification:** `43 passed, 21 warnings in 5.92s` (`test_segment04_student_engine.py`, `test_student_workflow.py`, `test_segment03_api_business_logic.py`, `test_ml_boundary.py`, `test_ml_integration.py`). Zero changes to Gig Worker ML pipeline, frozen artifacts, or policy version `credora-student-deterministic v1.2.0`.

---

## 26. Segment 05 Remediation Addendum — Gig Worker ML Pipeline

**Branch:** `inti-dev`  
**Date:** 2026-12-30  
**Detailed Report:** [SEGMENT_05_GIG_WORKER_ML_REMEDIATION_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/SEGMENT_05_GIG_WORKER_ML_REMEDIATION_REPORT.md)

| Finding ID | Original Severity | Disposition | Resolution Evidence |
| :--- | :---: | :--- | :--- |
| **ML-01** | CRITICAL | **VERIFICATION_PENDING** | `backend/app/services/model_version.py` now runs `FeatureEngineer().transform(df)` before `preprocessor.transform(df_engineered)` so all 9 `feat_eng_*` features are computed instead of imputed to constant medians. Live global SHAP aggregation pending (`VERIFY-S05-01`). |
| **ML-02** | HIGH | **VERIFIED_RESOLVED** | `TelemetryFeaturePipeline.extract_features()` now sorts payouts and shifts chronologically before feature math. Verified by `test_ml02_unsorted_telemetry_produces_identical_features`. |
| **ML-03** | HIGH | **VERIFIED_RESOLVED** | Added payout/shift deduplication and rejected `None`/`NaN`/`Inf`/negative payout amounts. Verified by `test_ml03_duplicate_and_invalid_payouts_filtered`. |
| **ML-06** | MEDIUM | **VERIFIED_RESOLVED** | Added `_first_not_none()` helper replacing truthy `or` expressions so legitimate `0.0` values are preserved. Verified by `test_ml06_legitimate_zero_values_not_dropped_by_truthy_or`. |
| **ML-07** | MEDIUM | **VERIFIED_RESOLVED** | `_parse_date()` converts timezone-aware datetimes to UTC before `.date()`; `explicit_observed_days` clamped to `[0, 90]`. Verified by `test_ml07_utc_date_parsing_and_clamped_observed_days`. |
| **ML-08** | MEDIUM | **PARTIALLY_REMEDIATED** | `compute_global_shap()` now respects `settings.ML_PREPROCESSOR_PATH`; `ML_MODEL_PATH` fallback, audit action label, and bare `except` blocks remain open for cleanup. |
| **ML-09** | LOW | **PARTIALLY_REMEDIATED** | Added `loan_purpose` to `optional_candidates` (18 items matching `feature_derivation.py`). `ml_model_adapter.py:496` `utilization` clipping remains open. |
| **ML-04** | HIGH | **OPEN** | Unpinned ML deps & sklearn `1.9.1` vs `1.6.1` mismatch still open (frozen artifacts intentionally untouched). |
| **ML-05** | MEDIUM | **OPEN** | Optimistic defaults for optional features in `ml_model_adapter.py` left intact to avoid silently altering frozen-model scoring without recalibration. |

**Artifact Integrity:** All 6 SHA-256 hashes under `models/artifacts/` are **identical** before and after Segment 05.  
**Verification:** `43 passed, 21 warnings in 5.78s` (`test_segment05_ml_pipeline.py`, `test_ml_boundary.py`, `test_ml_integration.py`, `test_segment04_student_engine.py`, `test_student_workflow.py`). Student engine untouched.

---

## 27. Segment 06 Remediation Addendum — Applicant Frontend & Workflows

**Branch:** `inti-dev`  
**Date:** 2026-12-30  
**Detailed Report:** [SEGMENT_06_APPLICANT_FRONTEND_WORKFLOW_REMEDIATION_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/SEGMENT_06_APPLICANT_FRONTEND_WORKFLOW_REMEDIATION_REPORT.md)

| Finding ID | Original Severity | Disposition | Resolution Evidence |
| :--- | :---: | :--- | :--- |
| **FE-01** | CRITICAL | **VERIFICATION_PENDING** | Restored all document-request domain types in `frontend/packages/types/index.ts` alongside `OperationalAlert*` and `AuditLogEntry`. Static check passed; `tsc`/build pending (`VERIFY-S01-03`). |
| **FE-02** | CRITICAL | **VERIFICATION_PENDING** | Restored all `BackendDocument*` transport types in `frontend/packages/api/types.ts`. Static check passed; `tsc`/build pending (`VERIFY-S01-03`). |
| **FE-03** | CRITICAL | **VERIFICATION_PENDING** | Restored missing imports/adapters in `frontend/packages/api/index.ts` and hardened `downloadSubmittedDocumentFile()` with `AbortController` timeout + `onUnauthorized` on 401. Static check passed; `tsc`/build pending (`VERIFY-S01-03`). |
| **FE-04** | CRITICAL | **VERIFICATION_PENDING** | Removed duplicate `AdaptedSectorRisk` interface and restored `adaptSubmittedDocument()` & `adaptDocumentRequest()` in `frontend/packages/api/adapters.ts`. Static check passed; `tsc`/build pending (`VERIFY-S01-03`). |
| **FE-06** | CRITICAL | **VERIFICATION_PENDING** | Restored `FileText`/`Upload` imports, `documentRequests`/`selectedFiles`/`uploadErrors`/`submittingIds`/`submissionSuccess` state, and upload validation/submit handlers in `frontend/apps/web/app/user/applications/[id]/page.tsx`. Static check passed; live browser/build pending (`VERIFY-S01-03`, `VERIFY-S06-01`). |
| **FE-07** | MEDIUM | **VERIFICATION_PENDING** | Replaced `user.email.includes('student')` heuristic in `MobileNav.tsx` and `Sidebar.tsx` with persisted `profile.applicant_segment === 'STUDENT'`. Fixed React Rules of Hooks ordering in `MobileNav.tsx`. |

*(Out of scope for Segment 06: `FE-05` reviewer/admin `admin/applications/[id]/page.tsx` remains `OPEN` for Segment 07. Backend, Student engine, and Gig Worker ML artifacts were untouched.)*

---

## 28. Segment 07 Remediation Addendum — Reviewer, Admin & Operational Workflows

**Branch:** `inti-dev`  
**Date:** 2026-12-30  
**Detailed Report:** [SEGMENT_07_REVIEWER_ADMIN_OPERATIONAL_REMEDIATION_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/SEGMENT_07_REVIEWER_ADMIN_OPERATIONAL_REMEDIATION_REPORT.md)

| Finding ID | Original Severity | Disposition | Resolution Evidence |
| :--- | :---: | :--- | :--- |
| **FE-05** | CRITICAL | **VERIFICATION_PENDING** | Removed duplicate `Clock` import, restored `DocumentRequest`/`DocumentType`/`AllowedFileType` imports, replaced undefined `reviewerId`/`reviewPayload` with a single validated `reviewPayload` using `user?.id`, eliminated the duplicate `api.createReview()` call, and replaced 3 native `alert()` calls with `setReviewError(...)` in `frontend/apps/web/app/admin/applications/[id]/page.tsx`. Static verification passed; `tsc`/build and live browser E2E pending (`VERIFY-S01-03`, `VERIFY-S07-01`). |

*(Backend `analytics.py`, `audit.py`, `operational_alerts.py`, and `reviews.py` were previously verified as properly role-gated with `REVIEWER`/`ADMIN`. All 6 merge-broken frontend files from `7b10ef2` are now restored.)*

---

## 29. Segment 08 Remediation Addendum — Frontend-Backend Integration & UI Reliability

**Branch:** `inti-dev`  
**Date:** 2026-12-30  
**Detailed Report:** [SEGMENT_08_FRONTEND_BACKEND_INTEGRATION_REMEDIATION_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/SEGMENT_08_FRONTEND_BACKEND_INTEGRATION_REMEDIATION_REPORT.md)

| Finding ID | Original Severity | Disposition | Resolution Evidence |
| :--- | :---: | :--- | :--- |
| **FE-09** | INFORMATIONAL | **PARTIALLY_REMEDIATED** | Added `"typecheck": "tsc --noEmit"` to `frontend/apps/web/package.json` so root `npm run typecheck --workspaces --if-present` includes `apps/web`. Dependencies left untouched to avoid lockfile drift; `@parakh/api` workspace entry & `apps/mobile` fate remain open. |
| **Query / Cache Isolation** | ADDITIONAL | **VERIFICATION_PENDING** | `providers.tsx` hardened with `mutations: { retry: 0 }` and no query retries on `401`/`403`/`404`. `AuthContext.tsx` now calls `queryClient.clear()` on both `logout()` and mid-session `401` (`onUnauthorized`). |
| **HTTP Security Headers** | ADDITIONAL | **VERIFICATION_PENDING** | Added `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, and `Permissions-Policy` headers in `frontend/apps/web/next.config.ts`. |

**Artifact Integrity:** All 6 SHA-256 hashes under `models/artifacts/` verified unchanged. Static checks passed; live build, hydration, and browser verification remain tracked under `VERIFY-S01-03` and `VERIFY-S08-01`.

---

## 30. Segment 09 Remediation Addendum — Deployment, Configuration, Performance & Reliability

**Branch:** `inti-dev`  
**Starting Commit:** `7a5cbbf`  
**Date:** 2026-12-30  
**Detailed Report:** [SEGMENT_09_DEPLOYMENT_CONFIGURATION_PERFORMANCE_RELIABILITY_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/SEGMENT_09_DEPLOYMENT_CONFIGURATION_PERFORMANCE_RELIABILITY_REPORT.md)

| Finding ID | Original Severity | Disposition | Resolution Evidence |
| :--- | :---: | :--- | :--- |
| **OPS-01** | MEDIUM | **VERIFICATION_PENDING** | Added explicit `UPLOAD_DIR: /data/documents`, `CORS_ORIGINS`, and `/ready` healthcheck in `docker-compose.yml`; added non-root users (`appuser` in `backend/Dockerfile`, `nextjs` in `frontend/Dockerfile`), writable `/data/documents` ownership, and `/ready` `HEALTHCHECK`. `data/` copy is documented and retained because `compute_global_shap()` reads it on demand. Static checks passed in `backend/tests/test_segment09_deployment.py`; live container build/boot pending (`VERIFY-S09-01`). |
| **Production SQLite Guard** | ADDITIONAL | **VERIFIED_RESOLVED** *(unit)* | `Settings.validate_production_secrets()` in `backend/app/core/config.py` now explicitly rejects `sqlite:` URLs when `APP_ENV=production`. Verified in `test_segment09_deployment.py`. |
| **Readiness Endpoint (`/ready`)** | ADDITIONAL | **VERIFICATION_PENDING** | Kept `GET /health` as a lightweight liveness probe and added `GET /ready` in `backend/app/main.py` executing `SELECT 1` (HTTP `200` connected / `503` unavailable, no secrets leaked). Live `TestClient` test skipped locally due to missing `python-multipart` (`VERIFY-S09-01`). |
| **OPS-02** | HIGH | **OPEN** | `.github/workflows/backend-ci.yml` still triggers only on `main` and runs only `tests/test_student_workflow.py`. Tracked for future CI expansion. |
| **OPS-03** | LOW | **OPEN** | No `vercel.json` in repo; live Vercel deployment (`https://credora-sable-zeta.vercel.app/`) connectivity and CORS parity cannot be verified in this offline sandbox (`VERIFY-S09-02`). |

**Repository Identity Note:** Local `origin` remote is `git@github.com:Guneshbari/PARAKH.git` (the repository's original name prior to CREDORA branding). No remote URL was changed.  
**Artifact Integrity:** All 6 frozen ML artifact SHA-256 hashes under `models/artifacts/` match the Segment 05 baseline.

---

## 31. Segment 10 Remediation Addendum — Complete Regression, End-to-End Validation & Final Closure

**Branch:** `inti-dev`  
**Starting Commit:** `4d3b6d9`  
**Date:** 2026-12-30  
**Final Verdict:** **`FINAL IMPLEMENTATION ACCEPTED — VERIFICATION PENDING`**  
**Detailed Report:** [SEGMENT_10_COMPLETE_REGRESSION_FINAL_CLOSURE_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/SEGMENT_10_COMPLETE_REGRESSION_FINAL_CLOSURE_REPORT.md)

### Regression Execution Summary (Exact Local Results)
- **Backend Runnable Suite (19 test files):** **`193 passed, 14 skipped, 22 warnings in 14.52s`** (exit `0`).
- **Backend Router Files (24 test files):** Blocked at collection time due to missing `python-multipart` in local Python 3.9.25 (declared in `backend/requirements.txt`).
- **ML, Data & Benchmark Suite (`tests/ml`, `tests/data`, `tests/benchmarks/test_benchmark_metrics.py`):** **`299 passed, 1 failed, 95 warnings in 30.02s`** (exit `1`). Sole failure is the known `ML-04` sklearn version mismatch: `test_predicted_probabilities_bounded` (`AttributeError: 'LogisticRegression' object has no attribute 'multi_class'`, artifact `1.9.1` vs local `1.6.1`).
- **`tests/benchmarks/test_impact_benchmark.py`:** Blocked by missing `seaborn` (declared in `requirements-ml.txt`).
- **Frontend (`frontend/node_modules` absent, offline sandbox):** `npm ci`, `typecheck`, `lint`, `next build`, and browser E2E checks remain blocked (`VERIFY-S01-03`, `VERIFY-S06-01`, `VERIFY-S07-01`, `VERIFY-S08-01`).
- **CI Workflow (`OPS-02` → `PARTIALLY_REMEDIATED`):** Expanded `.github/workflows/backend-ci.yml` to trigger on `[main, inti-dev]` and run all 19 runnable backend regression test files (`yaml.safe_load` valid). Live GitHub Actions execution + PG 16 / `ML-04` / frontend jobs remain pending.

### Final Closure Status
- **Tracker Totals:** **46** findings (`VERIFIED_RESOLVED`: 12, `VERIFICATION_PENDING`: 17, `IMPLEMENTED_UNVERIFIED`: 2, `PARTIALLY_REMEDIATED`: 10, `DEFERRED`: 1, `OPEN`: 4) and **19** preserved `VERIFY-*` items.
- **Frozen ML Artifacts & Student Policy:** All 6 SHA-256 digests under `models/artifacts/` verified unchanged before and after testing; `credora-student-deterministic v1.2.0` untouched.
- **Secret Hygiene:** 0 tracked `.env`/`.pem`/`.key`/`.p12` files (excluding `.env.example`); 0 private-key markers.

---

## 32. Final Issue Resolution, Full-Stack Verification & Playwright Browser E2E Addendum

**Branch:** `inti-dev`  
**Baseline Commit:** `1fa2ff7`  
**Date:** 2026-12-30  
**Final Verdict:** **`IMPLEMENTATION ACCEPTED — PARTIAL VERIFICATION`**

### Key Resolutions & Verified Results
- **`ML-04` (`VERIFIED_RESOLVED`):** Pinned `scikit-learn==1.9.1` in `backend/requirements.txt` and `requirements-ml.txt`. Full Python 3.11 ML/data/benchmark suite passed **`312 passed, 0 failed, 22 warnings`** (including `test_predicted_probabilities_bounded` and `test_impact_benchmark.py`, 0 `InconsistentVersionWarning`s).
- **`ST-08` (`VERIFIED_RESOLVED`):** Updated `StudentService._apply_verification()` in `backend/app/services/student.py` to preserve original `evidence_provenance` independently of `verification_status`. Regression test `test_st08_verification_preserves_original_evidence_provenance` passed. Section 6 tracker inconsistency reconciled.
- **`ML-05` (`OPEN` — Model Governance Decision):** Quantified all 17 adapter defaults vs `CreditRiskPreprocessor.fitted_medians_`. Because defaults are mixed (some optimistic, some conservative), silently replacing them shifts scores materially; left open pending explicit ML governance approval.
- **`OPS-03` (`PARTIALLY_REMEDIATED`):** Live Vercel frontend (`https://credora-sable-zeta.vercel.app/`) verified reachable (`HTTP/2 200`, HSTS + security headers present, 0 console errors/warnings, proper unauthenticated redirects on `/user/dashboard` and `/admin/dashboard`, 0 horizontal overflow across `360x800`, `768x1024`, `1280x720`, and `1440x900`). Live backend URL/CORS/auth parity pending (`VERIFY-S09-02`).
- **Frontend Build & Typecheck Fixes (`VERIFY-S01-03`, `VERIFY-S01-04` PASSED):** Fixed 5 real `tsc --noEmit` errors across `frontend/apps/web/app/admin/applications/[id]/page.tsx` (missing `Eye`/`Download`, typed `BackendReviewOutcomeCreate`) and `frontend/packages/api/index.ts` (swapped `ApiError` constructor argument order). `npm ci`, `npm run typecheck` (0 errors), and `npm --workspace=web run build` (`20/20` static pages, 3 dynamic routes) all passed. `npm run lint` reported 127 pre-existing problems (81 errors, 46 warnings — mostly `@typescript-eslint/no-explicit-any`).
- **Previously Skipped Python 3.11 Router & SHAP Suites:** `VERIFY-S01-01` (all 6 security router tests after fixing missing `gig_work_type` in test fixture), `VERIFY-S03-01` (`test_document_requests.py`), `VERIFY-S05-01` (`test_batch_d_shap_and_history.py`), and `test_live_readiness_endpoint_returns_200_and_503` all passed. Fixed 2 missing `typing.Any` imports in `test_phase13a2_sufficiency_gate.py` and `test_phase13a3_telemetry_pipeline.py`.

See full reports:
- [CREDORA_FINAL_ISSUE_RESOLUTION_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/CREDORA_FINAL_ISSUE_RESOLUTION_REPORT.md)
- [CREDORA_PLAYWRIGHT_FULL_WEBSITE_E2E_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/CREDORA_PLAYWRIGHT_FULL_WEBSITE_E2E_REPORT.md)
- [CREDORA_FINAL_VERIFICATION_EVIDENCE.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/CREDORA_FINAL_VERIFICATION_EVIDENCE.md)

---

## 33. Frontend ESLint Remediation Addendum (`0 Errors, 0 Warnings`)

**Branch:** `inti-dev`  
**Triggering CI Run:** `52790339000` (`frontend-lint-typecheck-build`)  
**Date:** 2026-12-30  
**Report:** [CREDORA_FRONTEND_ESLINT_REMEDIATION_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/CREDORA_FRONTEND_ESLINT_REMEDIATION_REPORT.md)

Resolved **all 79 ESLint errors and 46 warnings** across 28 frontend files (`63` `no-explicit-any`, `15` `set-state-in-effect`, `1` `preserve-manual-memoization`, `42` `no-unused-vars`, `4` `exhaustive-deps`) with **zero** rule suppressions or `eslint-disable` comments. Verified: `eslint` **`0 errors, 0 warnings`**, `npm run typecheck` **exit `0`**, `npm --workspace=web run build` **exit `0` (`20/20` static pages, `3` dynamic routes)**.

---

## 34. Segment 11 Addendum — Authenticated E2E Playwright Suite & 6/6 Green CI Baseline

**Branch:** `inti-dev`  
**6/6 Green CI Run (`72b5d2e`):** https://github.com/Guneshbari/PARAKH/actions/runs/52799060593  
**7-Job Authenticated E2E Run (`e651b22`):** https://github.com/Guneshbari/PARAKH/actions/runs/52800765203 *(in progress)*  
**Report:** [CREDORA_AUTHENTICATED_E2E_VERIFICATION_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/CREDORA_AUTHENTICATED_E2E_VERIFICATION_REPORT.md)

All 6 baseline CI jobs (`backend-unit-security-api`, `postgresql-16-integration`, `ml-regression-and-benchmarks`, `frontend-lint-typecheck-build`, `docker-production-smoke`, `playwright-public-responsive-smoke`) passed on commit `72b5d2e`. Added the mandatory 7th job **`authenticated-playwright-e2e`** exercising real UI login, Student, Gig Worker, Reviewer, Admin, RBAC, cross-applicant isolation, negative security, and PostgreSQL persistence. `ML-05` (`OPEN`) and `OPS-03` (`PARTIALLY_REMEDIATED`) remain preserved.

---

## 35. Segment 11C Addendum — 7/7 Green Full-Stack CI (`6ad1c08`) & Layer-Attributed E2E

**7/7 Green Full-Stack CI (`6ad1c08`):** https://github.com/Guneshbari/PARAKH/actions/runs/52804581326  
**Backend Regression CI (`6ad1c08`):** https://github.com/Guneshbari/PARAKH/actions/runs/52804581329 (`success`)  

All 7 jobs in `CREDORA Full-Stack CI` passed on commit `6ad1c08`, including `authenticated-playwright-e2e` with masked disposable CI-only accounts, genuine Admin portal login, and UI RBAC mismatch rejection. `authenticated-full-stack.mjs` now tags every check by execution layer (`UI`, `API`, `DB`) and asserts PostgreSQL-backed content across Student, Gig Worker, Reviewer, and Admin pages. `ML-05` (`OPEN`) and `OPS-03` (`PARTIALLY_REMEDIATED`) remain honestly preserved.

---

## 36. Segment 11D Addendum — Student Profile Rendering Assertion Fix

**Previous Run (`3a030af`, `run 52816705981`):** 6/7 jobs `success`; `authenticated-playwright-e2e` failed at line 164 because `institution_name` is rendered inside an `<Input>` on `/user/student?tab=academic` (`inputValue()`), not as `innerText()` on the default `summary` tab. Fixed in `frontend/apps/web/e2e/authenticated-full-stack.mjs` with condition-based waits (`STUDENT SEGMENT` badge + `inputValue() === 'CI Verification Institute'`).

---

## 37. Segment 12 Addendum — Final Verification Reconciliation & UI E2E Upgrades

**Baseline CI Runs (`3a2065b`):**
- `CREDORA Full-Stack CI` [`52818050676`](https://github.com/Guneshbari/PARAKH/actions/runs/52818050676): **7/7 jobs `success`**
- `Backend Regression & Integrity CI` [`52818050274`](https://github.com/Guneshbari/PARAKH/actions/runs/52818050274): **`success`**
- **Report:** [CREDORA_SEGMENT_12_FINAL_VERIFICATION_RECONCILIATION_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/CREDORA_SEGMENT_12_FINAL_VERIFICATION_RECONCILIATION_REPORT.md)

**Reconciliation:** Reconciled all **19 original `VERIFY-*` IDs** (`11 VERIFIED`, `5 PARTIALLY_VERIFIED`, `2 PENDING`, `1 EXTERNALLY_BLOCKED`) and all **46 findings** (`27 VERIFIED_RESOLVED`, `6 VERIFICATION_PENDING`, `1 IMPLEMENTED_UNVERIFIED`, `10 PARTIALLY_REMEDIATED`, `1 DEFERRED`, `1 OPEN`). Upgraded `authenticated-full-stack.mjs` so Student application/consent/assessment (`?tab=apply`) and Reviewer `RECORD_OUTCOME` single-POST submission (`/admin/applications/[id]`) execute directly through the browser UI. `ML-05` (`OPEN`, governance) and `OPS-03` (`PARTIALLY_REMEDIATED`, external prod backend) remain preserved.

---

## 38. Segment 13 Addendum — PostgreSQL Migration Lineage, Concurrency & Restart Persistence Verification

**Verification Commit:** `92bfef7`  
**Verified CI Runs:**
- `CREDORA Full-Stack CI` [`52823245754`](https://github.com/Guneshbari/PARAKH/actions/runs/52823245754): **7/7 jobs `success`**
- `Backend Regression & Integrity CI` [`52823245774`](https://github.com/Guneshbari/PARAKH/actions/runs/52823245774): **`success`**
- **Report:** [CREDORA_SEGMENT_13_DATABASE_INTEGRITY_VERIFICATION_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/CREDORA_SEGMENT_13_DATABASE_INTEGRITY_VERIFICATION_REPORT.md)

Closed `VERIFY-S02-04` (live Alembic upgrades from `e7f5b0c34d16` and `f1a2b3c4d5e6` to `b2c3d4e5f6a7` with data preservation), `VERIFY-S02-05` (multi-connection PostgreSQL 16 concurrency with `threading.Barrier`, `SELECT ... FOR UPDATE`, and `IntegrityError` rollback), and `VERIFY-S02-06` (Docker Compose `backend` + `postgres` restart persistence on persistent volume `postgres_data`), promoting `DB-POOL` to `VERIFIED_RESOLVED`. `ML-05` (`OPEN`) and `OPS-03` (`PARTIALLY_REMEDIATED`) remain preserved.

---

## 39. Segment 14A Addendum — Production Backend Deployment Readiness & Blueprint

**Report:** [CREDORA_SEGMENT_14A_BACKEND_DEPLOYMENT_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/CREDORA_SEGMENT_14A_BACKEND_DEPLOYMENT_REPORT.md)

Hardened `backend/app/core/config.py` (normalizing `postgres://` and `postgresql://` to `postgresql+psycopg://` for managed PG providers) and `backend/docker-entrypoint.sh` (`RUN_MIGRATIONS_ON_STARTUP` toggle for controlled pre-deploy migrations + dynamic `$PORT` and `--proxy-headers` in production). Added [render.yaml](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/render.yaml), [backend/.env.production.example](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/backend/.env.production.example), and `backend/tests/test_segment14a_deployment_readiness.py`. Actual cloud deployment was not executed because no hosting provider credentials are present in this environment; `OPS-03` (`PARTIALLY_REMEDIATED`) and `VERIFY-S09-02` (`EXTERNALLY_BLOCKED`) remain unchanged pending Segment 14B.

---

## 40. Segment 14C Addendum — Final Code-Level Closure Audit, Remediation & Post-Deployment Runbook

**Starting Commit:** `da50036`  
**Reports:**
- [CREDORA_SEGMENT_14C_FINAL_CODE_AUDIT_AND_REMEDIATION_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/CREDORA_SEGMENT_14C_FINAL_CODE_AUDIT_AND_REMEDIATION_REPORT.md)
- [CREDORA_POST_DEPLOYMENT_VERIFICATION_README.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/CREDORA_POST_DEPLOYMENT_VERIFICATION_README.md)

Audited all remaining non-`VERIFIED_RESOLVED` findings and non-`VERIFIED` `VERIFY-*` items. Hardened `SEC-03` (`_sanitize_content_disposition_filename` with path-traversal, CRLF, quote, empty-name, and RFC 5987 UTF-8 handling) and `ML-08` (`Settings.ML_MODEL_PATH` + `AuditAction.MODEL_SHAP_COMPUTED`), and added regression + live PostgreSQL 16 tests in `backend/tests/test_segment14c_closure_remediation.py` (`SEC-01`, `SEC-03`, `ST-07`, `BE-05`, `ML-08`). Promoted `SEC-03`, `ST-07`, `BE-05`, `FE-05`, `FE-07`, `ML-08`, and `OPS-02` to `VERIFIED_RESOLVED` (`35/46` resolved; `14/19` `VERIFY-*` verified). `ML-05` (`OPEN`, governance) and `OPS-03`/`VERIFY-S09-02` (production backend not yet deployed) remain preserved.

---

## 41. Priority 1 Audit Addendum — FlexiCredit Evolution Foundation

**Starting Commit:** `aa9a1c0`  
**Programme Index:** [docs/implementation-priorities/README.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/README.md)  
**Priority 1 Report:** [COMPLETED_PRIORITY_01_SYSTEM_AUDIT_AND_FOUNDATION.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_01_SYSTEM_AUDIT_AND_FOUNDATION.md)

Completed the full repository audit and integration blueprint for the **FlexiCredit Evolution (Priorities 2–8)** programme without modifying Student policy (`credora-student-deterministic v1.2.0`), frozen ML artifacts (`models/artifacts/*`), database migrations (head `b2c3d4e5f6a7`), or public API contracts. Recorded baseline verification (`196 passed, 14 skipped` in CI offline backend subset; `286 passed, 1 failed` in local Py3.9 ML/data due to `ML-04` local `sklearn 1.6.1` vs `1.9.1`; frontend `eslint 0E/0W`, `tsc --noEmit` 0 errors, `next build` 20/20 routes; all 6 frozen ML artifact SHA256 hashes verified unchanged). All historical remediation findings (`ML-05`, `OPS-03`, `VERIFY-S09-02`, etc.) remain preserved.

---

## 42. Priority 2 Addendum — Multi-Source Income Aggregation Engine

**Starting Commit:** `952de72`  
**Specification:** [PRIORITY_02_MULTI_SOURCE_INCOME_AGGREGATION.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/PRIORITY_02_MULTI_SOURCE_INCOME_AGGREGATION.md)  
**Completion Report:** [COMPLETED_PRIORITY_02_MULTI_SOURCE_INCOME_AGGREGATION.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_02_MULTI_SOURCE_INCOME_AGGREGATION.md)

Implemented normalized `IncomeSource` and `IncomeEvent` models (Alembic head `c3d4e5f6a7b8`), deterministic `backend/app/flexicredit/` aggregation/idempotency/classification modules, `/api/v1/income/*` endpoints, synthetic multi-source worker profiles (`src/data/synthetic/income_profiles.py`), and the `/user/income` frontend workflow. Verified `27 passed, 1 skipped` in Priority 2 + model/migration tests, frontend `eslint 0E/0W` + `tsc` + `next build` (21/21 routes), and all 6 frozen ML artifact hashes unchanged.

---

## 43. Priority 3 Addendum — Income Scenario Simulation Engine

**Starting Commit:** `7ada237`  
**Specification:** [PRIORITY_03_INCOME_SCENARIO_SIMULATION.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/PRIORITY_03_INCOME_SCENARIO_SIMULATION.md)  
**Completion Report:** [COMPLETED_PRIORITY_03_INCOME_SCENARIO_SIMULATION.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_03_INCOME_SCENARIO_SIMULATION.md)

Implemented deterministic `OPTIMISTIC`, `EXPECTED`, `STRESS`, and `FIXED_MONTHLY_INCOME_BASELINE` income simulation (`backend/app/flexicredit/{scenario_assumptions,simulation}.py`), persisted `IncomeSimulationRun` (Alembic head `d4e5f6a7b8c9`), `/api/v1/income/simulations*` endpoints, `ScenarioComparisonPanel.tsx` on `/user/income`, and all 20 `SIM-BENCH-001`–`020` benchmarks (`10 passed, 1 skipped` locally). Student `v1.2.0` and all 6 frozen ML artifact hashes remain unchanged.

### 43.1 Priority 3 CI Remediation (`VERIFY-S02-04`)
In `CREDORA Full-Stack CI` run `52924364015`, 6/7 jobs passed and `postgresql-16-integration` failed (`128 passed, 2 failed`) because `backend/tests/test_segment13_postgresql_verification.py:148` still asserted the pre-Priority-2 head `b2c3d4e5f6a7` after `alembic upgrade head` instead of `d4e5f6a7b8c9`. Remediated by resolving the single Alembic head dynamically (`expected_head == "d4e5f6a7b8c9"`), expanding post-upgrade table checks to include `income_sources`, `income_events`, and `income_simulation_runs`, and adding offline lineage regression test `test_alembic_single_head_and_lineage_chain_through_priority3`.

---

## 44. Priority 4 Addendum — Dedicated Affordability Assessment Engine

**Starting Commit:** `6f7320a`  
**Specification:** [PRIORITY_04_DEDICATED_AFFORDABILITY_ENGINE.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/PRIORITY_04_DEDICATED_AFFORDABILITY_ENGINE.md)  
**Completion Report:** [COMPLETED_PRIORITY_04_DEDICATED_AFFORDABILITY_ENGINE.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_04_DEDICATED_AFFORDABILITY_ENGINE.md)

Implemented `credora-affordability-v1.0.0` (`backend/app/flexicredit/affordability/`), `AffordabilityAssessment` persistence (Alembic head `e5f6a7b8c9d0`), `/api/v1/affordability/*` endpoints, `AffordabilityAssessmentCard.tsx`, and `AFF-BENCH-001`–`024` (`15 passed, 1 skipped` locally). Student `v1.2.0` and all 6 frozen ML artifact hashes remain unchanged.

---

## 45. Priority 5 Addendum — Fixed-vs-Variable Comparison Dashboard & Explainable Report

**Starting Commit:** `de60de8`  
**Specification:** [PRIORITY_05_FIXED_VARIABLE_INCOME_COMPARISON_AND_EXPLAINABLE_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/PRIORITY_05_FIXED_VARIABLE_INCOME_COMPARISON_AND_EXPLAINABLE_REPORT.md)  
**Completion Report:** [COMPLETED_PRIORITY_05_FIXED_VARIABLE_INCOME_COMPARISON_AND_EXPLAINABLE_REPORT.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/implementation-priorities/COMPLETED_PRIORITY_05_FIXED_VARIABLE_INCOME_COMPARISON_AND_EXPLAINABLE_REPORT.md)

Implemented deterministic `flexicredit-report/v1.0.0` comparison & pure-Python PDF 1.4 report generation (`backend/app/flexicredit/{reporting,report_pdf}.py`), `/api/v1/flexicredit/*` endpoints, `FlexiCreditComparisonDashboard.tsx` (5 charts + HTML modal + PDF download), and `/admin/flexicredit` Reviewer synthetic demo workspace (`REP-BENCH-001`–`020` `22 passed`). No database migration required (`e5f6a7b8c9d0` preserved). Student `v1.2.0` and all 6 frozen ML artifact hashes remain unchanged.
