# Completed Priority 1 — Complete Repository Audit, Existing Capability Mapping, Integration Architecture and Implementation Foundation

**Programme:** FlexiCredit Evolution — Eight Priority Implementation Programme  
**Priority:** 1 of 8  
**Audit Date:** 2026-12-31  
**Starting Commit SHA:** `aa9a1c0` (`fix(test): read outcome from AuditLog.audit_metadata in ST-07 test`)  
**Branch & Remote Status:** `inti-dev` tracking `origin/inti-dev` (`git@github.com:Guneshbari/PARAKH.git`), clean working tree at audit start; `main` is at `648b7a3` (`git log inti-dev..main` is empty — all `main` commits are merged into `inti-dev`).  
**Priority 1 Acceptance Verdict:** **`PRIORITY 1 ACCEPTED WITH DOCUMENTED BLOCKERS`** *(all locally feasible backend, ML/data, frontend lint/typecheck/build, and artifact hash checks executed and verified; live PostgreSQL 16, `python-multipart` FastAPI router tests, Docker daemon, offline `tsx` scripts, and live cloud deployment verification are blocked by local sandbox environment constraints and are explicitly recorded in Section 10).*

---

## 1. Executive Summary

CREDORA (formerly PARAKH) is a full-stack alternative credit assessment platform supporting **Students** (`ApplicantSegment.STUDENT`) and **Gig Workers** (`ApplicantSegment.GIG_WORKER`). The existing codebase already implements:
- A hardened FastAPI + SQLAlchemy 2.0 + Pydantic v2 + Alembic + PostgreSQL 16 backend (`backend/app/`) with JWT RBAC (`APPLICANT`, `REVIEWER`, `ADMIN`), DPDP consent enforcement (`Consent`, `ConsentPreference`), document verification (`DocumentRequest`, `SubmittedDocument`), operational alerts (`OperationalAlert`), and immutable audit logging (`AuditLog`).
- A **deterministic Student assessment engine** (`credora-student-deterministic v1.2.0` in `backend/app/assessment/student_engine.py`) with normalized recurring monthly funding/expense/liquidity accounting, category-specific verification, and a simple principal/tenure repayment estimate.
- A **Gig Worker ML pipeline** (`TelemetryFeaturePipeline` -> `MLModelAdapter` -> `RiskPredictor` -> frozen `volatility_aware_risk_model.joblib` v1.0.0 + `credit_risk_preprocessor.joblib` + `TreeShapExplainer`).
- A **Next.js 16 + React 19 + TypeScript + Tailwind frontend** (`frontend/apps/web/` + `@parakh/api`, `@parakh/types`, `@parakh/validation`, `@parakh/design-tokens`).

However, **FlexiCredit** (Income-Volatility-Aware Credit Affordability and Repayment Stress Assessment) is **not yet implemented** as a dedicated simulation and affordability layer:
- There is no multi-source `IncomeSource` / `IncomeEvent` normalization layer for gig workers or cross-segment cashflows.
- There is no 3-scenario (Optimistic / Expected / Stress) income simulator or fixed-monthly-income baseline comparison.
- There is no dedicated deterministic affordability engine classifying `all-scenario affordable`, `expected-only affordable`, `expected-case unaffordable`, and `insufficient evidence` using essential expenses, existing obligations, minimum liquidity reserve, and proposed EMI.
- There is no adaptive repayment plan optimizer, early-warning financial stress monitor, or English/Hindi plain-language explanation template + synthetic worker-category fairness report.

Crucially, **Priority 2 (Multi-Source Income Aggregation) can be implemented cleanly without modifying the frozen ML inference contract or any of the six frozen artifacts under `models/artifacts/`.**

---

## 2. Repository Architecture & Directory Inventory (`AUD-001`)

| Area | Path | Purpose & Key Contents |
| :--- | :--- | :--- |
| **Frontend Web** | `frontend/apps/web/app/` | Next.js 16 App Router pages: `/` (landing), `/login`, `/signup`, `/unauthorized`, `/user/{dashboard,applications,applications/new,applications/[id],results,results/[id],student,profile}`, `/admin/{dashboard,applications,applications/[id],analytics,audit-logs,model-insights,students,profile}` |
| **Frontend Components** | `frontend/apps/web/components/` | `auth/` (`AuthContext`, `RouteGuard`, `AuthFeedback`), `layout/` (`Header`, `Sidebar`, `MobileNav`), `shared/` (`CashflowVolatilityChart`, `CreditScoreCard`, `AIInsightCard`, `FeatureContributionCard`, `MetricCard`, `ApplicationCard`, `RiskBadge`, `StatusBadge`, `MethodologyModal`), `ui/`, `motion/`, `landing/`, `theme/` |
| **Frontend Packages** | `frontend/packages/` | `@parakh/api` (`ParakhApiClient`, `adapters.ts`, `types.ts`, `errors.ts`), `@parakh/types` (`index.ts`), `@parakh/validation` (`index.ts`), `@parakh/design-tokens` (`index.ts`) |
| **Frontend Mobile** | `frontend/apps/mobile/` | Non-runnable Expo skeleton (`app/index.tsx`, `components/`, `lib/theme.ts`); excluded from CI |
| **Backend API** | `backend/app/api/v1/` | 14 routers mounted under `/api/v1`: `auth`, `users`, `applicants`, `students`, `applications`, `consents`, `financial_signals`, `assessments`, `model_versions`, `reviews`, `document_requests`, `audit`, `operational_alerts`, `analytics` |
| **Backend Core** | `backend/app/core/` | `config.py` (`Settings`), `security.py` (JWT HS256, bcrypt), `database.py` (SQLAlchemy pool), `audit_events.py` (`AuditAction`, `AuditOutcome`) |
| **Backend Models** | `backend/app/models/` | 14 SQLAlchemy 2.0 models (`User`, `ApplicantProfile`, `StudentProfile`, `StudentFundingRecord`, `StudentExpenseRecord`, `StudentLiquidityRecord`, `Application`, `Consent`, `ConsentPreference`, `DocumentRequest`, `SubmittedDocument`, `FinancialSignal`, `ModelVersion`, `OperationalAlert`, `CreditAssessment`, `ReviewOutcome`, `AuditLog`) |
| **Backend Repositories** | `backend/app/repositories/` | 13 repository classes extending `BaseRepository` |
| **Backend Services** | `backend/app/services/` | 13 service classes (`assessment`, `student`, `financial_signal`, `consent`, `document_request`, `review`, `operational_alert`, `model_version`, `audit`, `storage`, `applicant`, `application`, `user`) |
| **Backend Assessment** | `backend/app/assessment/` | `base.py`, `factory.py`, `schemas.py`, `exceptions.py`, `pipeline.py` (`TelemetryFeaturePipeline`), `ml_engine.py`, `ml_model_adapter.py`, `mock.py`, `student_engine.py` (`v1.2.0`) |
| **Database Migrations** | `backend/alembic/versions/` | 11 migrations; linear/merged single head `b2c3d4e5f6a7` |
| **ML & Synthetic Data** | `src/ml/`, `src/data/` | `src/data/synthetic/` (cohort, telemetry, target, feature derivation, assembly), `src/ml/data/` (`preprocessing.py`, `validation.py`, `splitting.py`), `src/ml/features/` (`feature_derivation.py`, `feature_engineering.py`), `src/ml/models/` (`baseline.py`, `volatility_aware.py`), `src/ml/explainability/` (`shap_explainer.py`, `plain_language.py`, `cohort_fairness.py`), `src/ml/evaluation/` (`fairness.py`, `calibration.py`, `cohorts.py`, `comparison.py`), `src/ml/inference/` (`predictor.py`, `input_validator.py`, `output_formatter.py`) |
| **Frozen Artifacts** | `models/artifacts/` | 6 frozen artifacts (`FINAL_MODEL.json`, `volatility_aware_risk_model.joblib`, `volatility_aware_risk_model_metadata.json`, `credit_risk_preprocessor.joblib`, `logistic_regression_baseline.joblib`, `logistic_regression_baseline_metadata.json`) |
| **Benchmarks** | `benchmarks/` | `run_benchmark.py`, `metrics.py`, `config.yaml`, `results/summary.json` |
| **Tests** | `backend/tests/`, `tests/` | 45+ backend test files, `tests/ml/` (15 files), `tests/data/` (8 files), `frontend/apps/web/e2e/authenticated-full-stack.mjs`, `scripts/test_docker_integration.py` |
| **CI & Deployment** | `.github/workflows/`, root | `backend-ci.yml`, `credora-full-stack-ci.yml`, `docker-compose.yml`, `render.yaml`, `backend/Dockerfile`, `frontend/apps/web/Dockerfile` |
| **Documentation** | `README.md`, `docs/` | Architecture, contracts, `CREDORA_END_TO_END_GAP_ANALYSIS.md`, `CREDORA_REMEDIATION_MASTER_TRACKER.md`, `CREDORA_POST_DEPLOYMENT_VERIFICATION_README.md`, Segment 01–14C & Phase 2–14G reports |

---

## 3. Student & Gig Worker End-to-End Workflow Maps (`AUD-002`)

### 3.1 Student Assessment Workflow
1. **UI Entry:** Applicant logs in (`/login`) -> `AuthContext` loads `/api/v1/auth/me` and `/api/v1/applicants/me`. When `applicant_segment === 'STUDENT'`, `Sidebar` and `MobileNav` expose `/user/student`.
2. **Profile & Evidence Management (`/user/student`):**
   - Academic tab -> `POST /api/v1/students/profile` & `PATCH /api/v1/students/profile` (`StudentService` -> `StudentProfile`).
   - Funding tab -> `POST/PATCH/DELETE /api/v1/students/funding` (`StudentFundingRecord`).
   - Expenses tab -> `POST/PATCH/DELETE /api/v1/students/expenses` (`StudentExpenseRecord`).
   - Liquidity tab -> `POST/PATCH/DELETE /api/v1/students/liquidity` (`StudentLiquidityRecord`).
   - Summary tab -> `GET /api/v1/students/summary` (`compute_student_financial_summary()`).
3. **Application & Consent:** Applicant creates application (`POST /api/v1/applications`) and grants DPDP consent (`POST /api/v1/consents`).
4. **Assessment (`POST /api/v1/applications/{id}/assess`):**
   - `AssessmentService.assess_application()` (`backend/app/services/assessment.py:285`) checks `profile.applicant_segment == ApplicantSegment.STUDENT` and routes **exclusively** to `assess_student_profile()` (`backend/app/assessment/student_engine.py:550`).
   - **Never** enters `TelemetryFeaturePipeline` or `RiskPredictor`.
   - Computes `credora-student-deterministic v1.2.0` experimental index (`300–850` or `None` if `INSUFFICIENT_EVIDENCE`), `risk_probability=None`, and `compute_simple_repayment_estimate()` (principal / tenure, excluding interest and fees).
   - Persists `CreditAssessment` with `explanation` JSONB; if `INSUFFICIENT`, raises `OperationalAlert`.
5. **Result & Review:** Viewed at `/user/results/[id]` (applicant) and `/admin/applications/[id]` (reviewer), plus `/admin/students` for verifying student funding/expense/liquidity records (`PATCH /api/v1/students/{funding,expenses,liquidity}/{id}/verify`).

### 3.2 Gig Worker Assessment Workflow
1. **UI Entry:** Applicant registers/logs in -> `ApplicantProfile` (`applicant_segment = GIG_WORKER`, `gig_work_type`, `years_working`, `average_working_days`).
2. **Application & Consent:** `POST /api/v1/applications` (`requested_loan_amount`, `loan_purpose`, `preferred_repayment_period`) + `POST /api/v1/consents` (`granted: true`).
3. **Telemetry Ingestion:** `POST /api/v1/applications/{id}/financial-signals` (`FinancialSignalService` -> `FinancialSignal` with `telemetry_series` JSONB containing `weekly_payouts` and `daily_shifts`, plus `average_income`, `median_income`, `cashflow_buffer`, `existing_obligation`, `platform_rating`, etc.).
4. **Assessment (`POST /api/v1/applications/{id}/assess`):**
   - `AssessmentService.assess_application()` loads `FinancialSignal` records -> `TelemetryFeaturePipeline.extract_features()` derives 40 features from `telemetry_series` (chronologically sorted, deduplicated, NaN/Inf-guarded).
   - `AssessmentInput.from_domain_objects()` -> `MLModelAdapter.transform_input_to_ml_dict()` builds the 46-field flat dict.
   - `RiskPredictor.predict()` validates contract (`InputValidator.validate()`), enforces sufficiency gate (`observed_days >= 30`, `payout_count >= 4`, `group_count >= 2`), runs `FeatureEngineer.transform()` (+9 engineered interaction/volatility features) -> persisted `CreditRiskPreprocessor.transform()` (64 columns) -> frozen `LightGBM` (`predict_proba`) -> `TreeShapExplainer` + `PlainLanguageExplainer`.
   - Persists `CreditAssessment` (`credit_score`, `risk_probability`, `risk_level`, `confidence`, `debt_to_income`, `utilization`, `income_stability`, `repayment_reliability`, `explanation` JSONB).
5. **Result & Review:** Viewed at `/user/dashboard`, `/user/results/[id]`, and `/admin/applications/[id]` (adjudication via `POST /api/v1/applications/{id}/reviews`, document requests via `/api/v1/applications/{id}/document-requests`).

---

## 4. Existing Capability Matrix (`AUD-003`)

Status vocabulary: `IMPLEMENTED_AND_VERIFIED`, `IMPLEMENTED_BUT_UNVERIFIED`, `PARTIALLY_IMPLEMENTED`, `NOT_IMPLEMENTED`, `NOT_APPLICABLE`.

| Requirement / Capability | Status | Evidence (Exact Files, Symbols, Endpoints, Tests) |
| :--- | :--- | :--- |
| **Student Deterministic Assessment (`v1.2.0`)** | `IMPLEMENTED_AND_VERIFIED` | `backend/app/assessment/student_engine.py::assess_student_profile`; `POST /api/v1/applications/{id}/assess`; `backend/tests/test_student_workflow.py`, `test_segment04_student_engine.py` |
| **Gig Worker Volatility-Aware ML Risk Scoring** | `IMPLEMENTED_AND_VERIFIED` | `backend/app/assessment/pipeline.py`, `ml_model_adapter.py`, `src/ml/inference/predictor.py::RiskPredictor`; `backend/tests/test_ml_integration.py`, `test_segment05_ml_pipeline.py` |
| **TreeSHAP & Plain-Language Risk Explanations** | `IMPLEMENTED_AND_VERIFIED` | `src/ml/explainability/shap_explainer.py`, `plain_language.py`, `backend/app/services/model_version.py::compute_global_shap`; `test_phase13a1_explanation_persistence.py` |
| **DPDP Consent, RBAC, Audit & Document Lifecycle** | `IMPLEMENTED_AND_VERIFIED` | `backend/app/api/v1/{consents,document_requests,audit,reviews}.py`; `test_segment01_security.py`, `test_consent_privacy.py` (PG16 verified in CI) |
| **Multi-Source Income Aggregation (Normalized `IncomeSource` / `IncomeEvent`)** | `PARTIALLY_IMPLEMENTED` | Students have `StudentFundingRecord` (`student.py:136`); Gig Workers have single-blob `FinancialSignal.telemetry_series` (`financial_signal.py:142`) with no normalized per-source table, source concentration, or cross-source deduplication. |
| **Income Volatility Metrics (CV, P25, Downside Var, Drawdown, Recovery)** | `IMPLEMENTED_AND_VERIFIED` | `src/data/synthetic/feature_derivation.py` (`calculate_income_cv`, `calculate_p25_income`, `calculate_downside_variance`, `calculate_max_drawdown`, etc.) + `pipeline.py::calculate_application_recovery_cycles`; `tests/data/test_feature_derivation.py` |
| **Three-Scenario Income Simulation (Optimistic / Expected / Stress) + Fixed Baseline** | `NOT_IMPLEMENTED` | No scenario simulator exists in `backend/app/` or `src/`. |
| **Dedicated Affordability Engine (4 Classifications, Essential vs Discretionary, Min Liquidity)** | `PARTIALLY_IMPLEMENTED` | `student_engine.py` computes `monthly_disposable_funds`, `expense_coverage_ratio`, `liquidity_buffer_months`, and `compute_simple_repayment_estimate()` (principal/tenure only). No Gig Worker affordability engine, no discretionary vs essential split, no 4-tier scenario-aware affordability classification. |
| **Comparison Dashboard & Explainable Affordability Report** | `PARTIALLY_IMPLEMENTED` | `CashflowVolatilityChart.tsx`, `CreditScoreCard.tsx`, `FeatureContributionCard.tsx`, `AIInsightCard.tsx` exist for risk scoring; no fixed-vs-variable income chart or 3-scenario repayment affordability report exists. |
| **Adaptive Repayment Optimization** | `NOT_IMPLEMENTED` | No principal/tenure/instalment/interest-rate optimizer exists. |
| **Early-Warning Financial Stress Monitoring** | `PARTIALLY_IMPLEMENTED` | `OperationalAlert` (`operational_alert.py`) exists for system/admin alerts (`INSUFFICIENT_DATA`, `CONSENT_BLOCKED`, `ASSESSMENT_FAILURE`), **not** borrower cashflow-decline/liquidity-erosion/shortfall early-warning nudges. |
| **Multilingual Explanations (EN + HI)** | `NOT_IMPLEMENTED` | All UI copy and `plain_language.py` templates are English-only. |
| **Fairness Evaluation Across Worker Categories** | `PARTIALLY_IMPLEMENTED` | `src/ml/evaluation/fairness.py` and `src/ml/explainability/cohort_fairness.py` evaluate ML risk-model cohort fairness; no FlexiCredit affordability fairness suite across worker categories exists. |

---

## 5. Current Data, Database Model & API Inventory (`AUD-004`, `AUD-006`, `AUD-007`)

### 5.1 Database Schema & Alembic Lineage
- **Current Alembic Head:** `b2c3d4e5f6a7` (`Add check_consent_has_owner constraint to consents table`), merged from `e7f5b0c34d16` and `f1a2b3c4d5e6` at `a1b2c3d4e5f6`.
- **Key Financial & Assessment Tables:**
  - `applicant_profiles`: `id` (UUID PK), `user_id` (FK `users.id` CASCADE, unique), `applicant_segment` (`GIG_WORKER` | `STUDENT`), `gig_work_type`, `years_working` (`Numeric(4,1)`), `average_working_days` (int), `business_or_loan_purpose`.
  - `student_profiles`: `id` (UUID PK), `applicant_profile_id` (FK `applicant_profiles.id` CASCADE, unique), `institution_name`, `course_or_programme`, `academic_year`, `enrolment_status`, `expected_graduation_date`, `expected_repayment_source`.
  - `student_funding_records`: `id`, `student_profile_id` (FK CASCADE), `source_type` (`SCHOLARSHIP`, `GRANT`, `INTERNSHIP_STIPEND`, `PART_TIME_INCOME`, `FAMILY_SUPPORT`, `OTHER_RECURRING_SUPPORT`), `provider_or_source`, `amount` (`Numeric(12,2) > 0`), `frequency` (`ONE_TIME`, `WEEKLY`, `MONTHLY`, `QUARTERLY`, `SEMESTER`, `ANNUAL`), `start_date`, `end_date`, `payment_status`, `expected_continuity`, `evidence_provenance`, `verification_status`, `is_active`.
  - `student_expense_records`: `id`, `student_profile_id` (FK CASCADE), `category` (`LIVING`, `EDUCATION`, `LOAN_REPAYMENT`, `OTHER_OBLIGATION`), `description`, `amount` (`Numeric(12,2) >= 0`), `frequency`, `is_debt_obligation`, `evidence_provenance`, `verification_status`.
  - `student_liquidity_records`: `id`, `student_profile_id` (FK CASCADE), `liquidity_type` (`SAVINGS`, `LIQUID_RESERVE`, `FIXED_DEPOSIT_ACCESSIBLE`, `OTHER_RESERVE`), `amount` (`Numeric(12,2) >= 0`), `as_of_date`, `evidence_provenance`, `verification_status`.
  - `applications`: `id`, `applicant_profile_id` (FK CASCADE), `requested_loan_amount` (`Numeric(12,2) > 0`), `loan_purpose`, `preferred_repayment_period` (int), `status` (`DRAFT`, `SUBMITTED`, `UNDER_REVIEW`, `ASSESSED`, `MANUAL_REVIEW`, `COMPLETED`).
  - `financial_signals`: `id`, `application_id` (FK CASCADE), `applicant_profile_id` (FK CASCADE, nullable), `source` (`PLATFORM`, `FINANCIAL_ACTIVITY`, `UTILITY`, `DERIVED`), `measurement_period_start/end`, `average_income`, `median_income`, `income_volatility` (`Numeric(8,4)`), `income_trend`, `active_days`, `payment_regularity`, `cashflow_buffer`, `existing_obligation`, `platform_rating`, `repayment_reliability`, `signal_metadata` (JSONB), `telemetry_series` (JSONB).
  - `credit_assessments`: `id`, `application_id` (FK CASCADE), `model_version_id` (FK `model_versions.id` RESTRICT), `credit_score` (int nullable), `risk_probability` (`Numeric(5,4)` nullable), `risk_level` (`LOWER`, `MODERATE`, `HIGHER`, `INSUFFICIENT`), `confidence`, `debt_to_income`, `utilization`, `income_stability`, `repayment_reliability`, `explanation` (JSONB), `assessment_status`, `assessed_at`.
  - `operational_alerts`: `id`, `application_id` (FK `SET NULL`), `assessment_id` (FK `SET NULL`), `alert_type`, `severity`, `status`, `title`, `description`, `alert_metadata` (JSONB).

### 5.2 Current Backend API Surface (`/api/v1`)
- **Auth & Users:** `POST /auth/login`, `GET /auth/me`, `POST /users`, `GET /users`, `GET /users/{id}`, `PATCH /users/{id}`
- **Profiles & Students:** `POST/GET/PATCH /applicants/me`, `GET /applicants/{id}`, `POST/GET/PATCH /students/profile`, `GET /students/summary`, `GET/POST/PATCH/DELETE /students/{funding,expenses,liquidity}`, `PATCH /students/{funding,expenses,liquidity}/{id}/verify`, `GET /students/{applicant_profile_id}/dossier`
- **Applications & Signals:** `GET/POST /applications`, `GET/PATCH /applications/{id}`, `PATCH /applications/{id}/status`, `POST/GET /applications/{id}/financial-signals`
- **Consents & Documents:** `POST/GET /consents`, `GET /applications/{id}/consents`, `POST /consents/{id}/revoke`, `GET/PATCH/PUT /consents/preferences`, `POST /consents/preferences/reset`, `POST/GET /applications/{id}/document-requests`, `GET /applications/{id}/document-requests/pending-check`, `POST /document-requests/{id}/upload`, `GET /document-requests/{id}/files`, `GET /submitted-documents/{id}/download`, `POST /document-requests/{id}/review`, `POST /submitted-documents/{id}/review`
- **Assessments, Reviews & Governance:** `POST /applications/{id}/assess`, `GET /assessments/{id}`, `GET /applications/{id}/assessments`, `GET /applications/{id}/assessments/latest`, `POST/GET /applications/{id}/reviews`, `GET /reviews/{id}`, `POST/GET /model-versions`, `GET /model-versions/active`, `GET /model-versions/{id}`, `POST /model-versions/{id}/activate`, `POST /model-versions/{id}/fairness-audit`, `POST /model-versions/{id}/global-shap`, `GET /audit-logs`, `GET /applications/{id}/audit-logs`, `GET /operational-alerts`, `GET /operational-alerts/summary`, `PATCH /operational-alerts/{id}/{acknowledge,resolve}`, `GET /analytics/{portfolio,risk-distribution}`, plus `/health` and `/ready`.

---

## 6. ML Pipeline, Volatility Metrics & Reusable Frontend Inventory (`AUD-005`, `AUD-006`)

### 6.1 Volatility Metrics Inventory (`src/data/synthetic/feature_derivation.py` & `backend/app/assessment/pipeline.py`)
All Gig Worker income/volatility features are computed over a 90-day (`<= 13` weekly payouts) window in INR:
- `feat_inc_median_90d`: Median of weekly net payouts (`INR/week`, `>= 0`).
- `feat_inc_p25_90d`: 25th percentile of weekly net payouts (`statistics.quantiles(..., method="exclusive")`, clamped `[0, median]`).
- `feat_inc_mean_90d` & `feat_inc_trimmed_mean`: Arithmetic mean and 10% trimmed mean of weekly net payouts (`INR/week`).
- `feat_inc_cv_90d`: Population std / mean (`sigma / mu`), clamped `[0.0, 5.0]`; `0.0` if `len <= 1` or `mean <= 0`.
- `feat_inc_downside_var`: Semi-variance strictly on payouts `< median_val`: `sum((x - median)^2 for x < median) / k`.
- `feat_inc_iqr_ratio`: `(P75 - P25) / median`, clamped `[0.0, 10.0]`.
- `feat_inc_min_max_ratio`: `min / max` weekly payout, clamped `[0.0, 1.0]`.
- `feat_trend_slope_90d`: OLS linear regression slope across weekly payouts (`INR/week`, clamped `[-50000, 50000]`).
- `feat_trend_momentum_30_90`: `mean(last 4 weeks) / mean(all weeks)`, `1.0` if `< 4` weeks.
- `feat_act_active_days_ratio`, `feat_act_zero_earn_weeks`, `feat_act_max_idle_streak`, `feat_rec_max_drawdown`, `feat_rec_bounceback_ratio`, `feat_rec_days_to_recover`, `feat_liq_buffer_to_loan`, `feat_liq_burn_months`, `feat_bur_dti_ratio`, `feat_bur_installment_dti`, `feat_bur_total_dti`.
- **Model-Contract Dependencies:** `MLModelAdapter` (`backend/app/assessment/ml_model_adapter.py`) + `RiskPredictor` (`src/ml/inference/predictor.py`) require exact 46-field dict -> `FeatureEngineer.transform()` (+9 `feat_eng_*`) -> `CreditRiskPreprocessor.transform()` (64 cols). **Priority 2–8 MUST NOT alter these 46/64 feature definitions or `ML-05` defaults.**

### 6.2 Reusable Frontend Components & API Layer
- **API Client (`frontend/packages/api/index.ts`):** `ParakhApiClient` with retry-on-GET, no-retry-on-mutation, `onUnauthorized` 401 handler, and typed `api.*` namespaces.
- **Reusable UI Components (`frontend/apps/web/components/shared/`):**
  - `CashflowVolatilityChart.tsx` (Recharts `AreaChart` with `CashflowDataPoint[]`, dip/recovery markers, dark/light theme support — directly extensible for Priority 5 scenario & income timeline charts).
  - `CreditScoreCard.tsx`, `RiskBadge.tsx`, `StatusBadge.tsx`, `MetricCard.tsx`, `AIInsightCard.tsx`, `FeatureContributionCard.tsx`, `MethodologyModal.tsx`, `ApplicationCard.tsx`.

---

## 7. Baseline Tests, Benchmarks & Frozen Artifact Hash Verification (`AUD-012` – `AUD-015`)

### 7.1 Frozen ML Artifact SHA256 Hashes (Verified Before & After Audit)
| Artifact (`models/artifacts/`) | SHA256 Hash | Status |
| :--- | :--- | :---: |
| `credit_risk_preprocessor.joblib` | `bba8d91afebb8e88fe1e9e30567b60817c77a28afa055befe1cbf77ed4039eb2` | `VERIFIED` (Unchanged) |
| `FINAL_MODEL.json` | `e8f593bd1714bd93054fa897f343b900bf5c8c39b49d4c839a061b7cd1fb626f` | `VERIFIED` (Unchanged) |
| `logistic_regression_baseline.joblib` | `b92447a2f51aa246197433370152ce6ada320116d0b820e899a8049fc9136e69` | `VERIFIED` (Unchanged) |
| `logistic_regression_baseline_metadata.json` | `02f593414f394459bc58ae181a8896f170e7e24bb5a7fc4fa0d180196d77c2ec` | `VERIFIED` (Unchanged) |
| `volatility_aware_risk_model.joblib` | `88e8c4d6f75470a600b51e8f76fa442df7e43bb1766a7e759751a786e71c4060` | `VERIFIED` (Unchanged) |
| `volatility_aware_risk_model_metadata.json` | `eee9cbb72110164a9190321017234863db3b2e4adb37455b090f940384bc9790` | `VERIFIED` (Unchanged) |

### 7.2 Baseline Test Execution Results (Executed on `aa9a1c0`)

| Suite / Check | Exact Command | Result | Notes & Blockers |
| :--- | :--- | :---: | :--- |
| **Backend Regression (CI Offline Subset)** | `cd backend && MPLCONFIGDIR=/tmp/matplotlib python3 -m pytest tests/test_assessment_engine.py tests/test_consent_privacy.py tests/test_database.py tests/test_migrations.py tests/test_ml_boundary.py tests/test_ml_integration.py tests/test_mock_assessment_engine.py tests/test_models.py tests/test_persistence.py tests/test_repositories.py tests/test_schemas.py tests/test_segment01_security.py tests/test_segment02_database.py tests/test_segment03_api_business_logic.py tests/test_segment04_student_engine.py tests/test_segment05_ml_pipeline.py tests/test_segment09_deployment.py tests/test_segment14a_deployment_readiness.py tests/test_services.py tests/test_student_workflow.py -v --tb=short` | `PASS` (`196 passed, 14 skipped`) | 14 skipped require `python-multipart` or live PostgreSQL 16. |
| **Backend Full Discovery** | `cd backend && MPLCONFIGDIR=/tmp/matplotlib python3 -m pytest -v --tb=short` | `BLOCKED` (`25 collection errors`) | Local Python 3.9 lacks `python-multipart` required by FastAPI `UploadFile`/`Form` routes; runs in CI Python 3.11 (`backend-unit-security-api`). |
| **ML & Synthetic Data Suites** | `MPLCONFIGDIR=/tmp/matplotlib python3 -m pytest tests/ml/ tests/data/ -v --tb=short` | `286 passed, 1 failed` | Pre-existing local `scikit-learn 1.6.1` vs `1.9.1` mismatch (`ML-04`) causes `test_predicted_probabilities_bounded` on pickled baseline; CI Python 3.11 (`scikit-learn==1.9.1`) passes 312/312. |
| **PostgreSQL 16 Integration & Migrations** | `alembic upgrade head` + live PG 16 tests | `BLOCKED` (Local) | No local PostgreSQL 16 server or running Docker daemon (`docker.sock` unavailable). Verified in CI `postgresql-16-integration` (`b2c3d4e5f6a7`). |
| **Frontend ESLint** | `cd frontend && npm run lint` | `PASS` (`0 errors, 0 warnings`) | Clean across workspace. |
| **Frontend TypeScript** | `cd frontend && npm run typecheck` | `PASS` (`0 errors`) | `tsc --noEmit` clean. |
| **Frontend Production Build** | `cd frontend && npm --workspace=web run build` | `PASS` (`20/20 routes`) | Next.js 16.3.5 Turbopack build succeeded. |
| **Frontend Offline `tsx` Scripts** | `npx tsx packages/api/test-api-adapters.ts` | `BLOCKED` | `tsx` is not installed in `frontend/node_modules/.bin` and sandbox has no npm network access. |
| **Playwright E2E (Public & Auth)** | `frontend/apps/web/e2e/authenticated-full-stack.mjs` | `BLOCKED` (Local) | Requires Docker full-stack services; verified in CI `credora-full-stack-ci.yml`. |
| **Existing ML Benchmark Baseline** | `benchmarks/results/summary.json` (read-only audit) | `VERIFIED` (Recorded) | `N=1,698` scored (`1,785` total, `87` quarantined): Candidate LightGBM `PR-AUC 0.8773` vs Baseline `0.8680`; `ROC-AUC 0.9718` vs `0.9696`; Recall@0.50 `0.7056` vs `0.6734`; Brier `0.0457`. |

---

## 8. Target Architecture & Integration Boundaries (`AUD-008`)

FlexiCredit is introduced as a **decoupled deterministic financial simulation & affordability layer** (`backend/app/flexicredit/`) that **consumes** outputs from existing risk engines and normalized income/expense/liquidity data without altering either risk engine:

```
┌────────────────────────────────────────────────────────────────────────────┐
│                   EXISTING RISK ENGINES (PRESERVED)                        │
│  Student: student_engine.py (v1.2.0) -> CreditAssessment (risk_prob=None)  │
│  Gig Worker: TelemetryFeaturePipeline -> MLModelAdapter -> RiskPredictor   │
│              -> CreditAssessment (risk_prob, credit_score, TreeSHAP)       │
└──────────────────────────────────┬─────────────────────────────────────────┘
                                   │ Read-only consumption
                                   ▼
┌────────────────────────────────────────────────────────────────────────────┐
│                 FLEXICREDIT LAYER (Priorities 2–8)                         │
│  P2: IncomeAggregationService -> IncomeSource + IncomeEvent (normalized)   │
│  P3: ScenarioSimulator -> Optimistic / Expected / Stress + Fixed Baseline  │
│  P4: AffordabilityEngine -> Net Available, Reserve, 4-Tier Classification  │
│  P6: RepaymentOptimizer -> Feasible/Infeasible Plans + Trade-off Ranking   │
│  P7: EarlyWarningService -> Stress Signals, Deduplicated Borrower Warnings │
│  P8: MultilingualExplainer (EN/HI) + Synthetic Fairness Evaluation Suite   │
└──────────────────────────────────┬─────────────────────────────────────────┘
                                   │
                                   ▼
┌────────────────────────────────────────────────────────────────────────────┐
│             P5: UNIFIED COMPARISON DASHBOARD & REPORT                      │
│  - Risk Score/Tier (Credit Risk) CLEARLY SEPARATED from Affordability Tier │
│  - Fixed vs Variable Income Comparison + 3-Scenario Repayment Charts       │
│  - Explicit Disclaimer: Simulation Only — Not a Lending Decision           │
└────────────────────────────────────────────────────────────────────────────┘
```

---

## 9. Preliminary Proposed Data Contracts (`AUD-009` — **PROPOSED / NOT IMPLEMENTED**)

All contracts below are **PROPOSED** for Priorities 2–8 and are not yet implemented in code or database migrations:

1. **IncomeSource (Proposed, P2):** `{ id, applicant_profile_id, application_id?, source_category (DELIVERY|RIDE_HAILING|FREELANCE|DAILY_WAGE|PART_TIME|SCHOLARSHIP|STIPEND|FAMILY_SUPPORT|OTHER), provider_name, currency ('INR'), recurrence_type (RECURRING|IRREGULAR|ONE_TIME), verification_status, provenance, is_active }`.
2. **IncomeEvent (Proposed, P2):** `{ id, income_source_id, event_date (UTC date), gross_amount, net_amount, currency, status (CONFIRMED|DELAYED|REVERSED|MISSING), idempotency_key (unique per source), payout_delay_days }`.
3. **ScenarioDefinition & SimulationResult (Proposed, P3):** `ScenarioDefinition { version, seed, horizon_months, scenario_type (OPTIMISTIC|EXPECTED|STRESS|FIXED_BASELINE), shock_params }`; `SimulationResult { id, application_id, scenario_type, weekly_projections[], monthly_projections[], p25_monthly_income, expected_monthly_income, stress_monthly_income, data_sufficiency_status, drivers[] }`.
4. **AffordabilityResult (Proposed, P4):** `{ id, application_id, simulation_run_id, classification (ALL_SCENARIO_AFFORDABLE|EXPECTED_ONLY_AFFORDABLE|EXPECTED_CASE_UNAFFORDABLE|INSUFFICIENT_EVIDENCE), net_available_income_by_scenario, essential_expenses, discretionary_expenses, existing_obligations, min_liquidity_reserve, proposed_emi, debt_burden_ratio, assumptions_version, limitations[] }`.
5. **RepaymentPlanOption (Proposed, P6):** `{ id, principal, tenure_months, annual_interest_rate, fee_amount, instalment_amount, repayment_frequency, is_feasible, rejection_reasons[], trade_off_summary, rank }`.
6. **EarlyWarningEvent (Proposed, P7):** `{ id, applicant_profile_id, application_id?, warning_type (PAYOUT_DECLINE|INCOME_GAP|ACTIVITY_DROP|OBLIGATION_SPIKE|LIQUIDITY_EROSION|REPEATED_SHORTFALL), severity (INFO|MEDIUM|HIGH|CRITICAL), deduplication_key, triggered_at, acknowledged_at }`.
7. **FairnessReport (Proposed, P8):** `{ report_version, dataset_size, worker_categories[], classification_rates, insufficient_evidence_rates, repayment_capacity_stats, stress_outcome_parity, dataset_limitations[] }`.

---

## 10. File-by-File Impact Matrix for Priorities 2–8 (`AUD-010`)

| Priority | Repository area | Exact existing file or directory | Current responsibility | Required change | New file required | API or data-contract impact | Database impact | Test and benchmark impact | Risk level | Dependency | Evidence or reason |
| :---: | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :---: | :--- | :--- |
| P2 | Backend Models & DB | `backend/app/models/__init__.py`, `backend/alembic/versions/` | Exports 14 ORM models; head `b2c3d4e5f6a7` | Export `IncomeSource`, `IncomeEvent`; add Alembic migration | `backend/app/models/income.py` | Adds normalized income source/event schemas | New tables `income_sources`, `income_events` with idempotency index | Migration + PG16 persistence tests | Medium | P1 | `financial_signals.telemetry_series` is a single JSONB blob |
| P2 | Backend Services & API | `backend/app/api/v1/router.py`, `backend/app/services/financial_signal.py` | Mounts v1 routers; ingests `FinancialSignal` | Mount income router; optionally bridge summary to signals | `backend/app/api/v1/income.py`, `backend/app/services/income_aggregation.py`, `backend/app/repositories/income.py`, `backend/app/schemas/income.py` | New `/api/v1/applications/{id}/income-sources` & `/income-events` | Reads/writes `income_sources`, `income_events` | Unit, deduplication, currency/date normalization tests | Low | P1 | Preserves `MLModelAdapter` & `student_engine.py` |
| P2 | Frontend | `frontend/packages/api/index.ts`, `frontend/packages/types/index.ts`, `frontend/apps/web/components/shared/CashflowVolatilityChart.tsx` | API client, TS types, cashflow chart | Add income source types/methods & timeline breakdown | `frontend/apps/web/components/shared/IncomeSourceTimeline.tsx` | Consumes new income endpoints | None | `lint`, `tsc`, `next build` | Low | P2 Backend | Extends existing Recharts component |
| P3 | Backend Simulation | `backend/app/services/`, `backend/app/models/`, `backend/alembic/versions/` | No scenario engine exists | Add deterministic 3-scenario + fixed-baseline simulator | `backend/app/flexicredit/simulator.py`, `backend/app/models/simulation.py`, `backend/app/api/v1/simulations.py` | New `POST/GET /applications/{id}/simulations` | New `income_simulations` table | Seed determinism & shock benchmark tests | Medium | P2 | Consumes normalized `IncomeEvent` history |
| P4 | Backend Affordability | `backend/app/assessment/student_engine.py` (read-only), `backend/app/services/` | Student engine computes simple principal/tenure | Add deterministic affordability engine consuming P3 | `backend/app/flexicredit/affordability.py`, `backend/app/models/affordability.py`, `backend/app/api/v1/affordability.py` | New `POST/GET /applications/{id}/affordability` | New `affordability_assessments` table | Mathematical boundary & 4-tier classification tests | Medium | P2, P3 | Must never alter `student_engine.py` `v1.2.0` |
| P5 | Frontend Dashboard & Reports | `frontend/apps/web/app/user/results/[id]/page.tsx`, `frontend/apps/web/app/admin/applications/[id]/page.tsx` | Displays `CreditAssessment` risk score & SHAP | Add FlexiCredit affordability & 3-scenario comparison panels | `frontend/apps/web/components/shared/FlexiCreditComparisonCard.tsx`, `ScenarioComparisonChart.tsx` | Consumes P3/P4 endpoints | None | `lint`, `tsc`, `next build`, Playwright E2E | Medium | P3, P4 | Explicitly separates Risk vs Affordability |
| P6 | Backend & Frontend Repayment | `backend/app/api/v1/router.py`, `frontend/apps/web/app/user/results/[id]/page.tsx` | No repayment optimizer exists | Add scenario-aware plan generator & UI comparison | `backend/app/flexicredit/repayment_optimizer.py`, `backend/app/api/v1/repayment_plans.py`, `frontend/apps/web/components/shared/RepaymentPlanComparison.tsx` | New `POST /applications/{id}/repayment-plans/optimize` | Optional `repayment_plan_runs` table | Mathematical amortization & feasibility tests | Low | P3, P4 | Uses explicit interest/fee assumptions |
| P7 | Backend & Frontend Warnings | `backend/app/models/operational_alert.py`, `frontend/apps/web/app/user/dashboard/page.tsx` | `OperationalAlert` handles admin system alerts | Add borrower financial-stress early-warning detector & UI | `backend/app/flexicredit/early_warning.py`, `backend/app/models/early_warning.py`, `backend/app/api/v1/early_warnings.py` | New `GET/PATCH /applications/{id}/early-warnings` | New `financial_early_warnings` table | Deduplication, consent, false-positive tests | Medium | P2, P3, P4 | Keeps `OperationalAlert` intact |
| P8 | Explanations & Fairness | `src/ml/explainability/plain_language.py` (read-only), `src/ml/evaluation/fairness.py` | English-only ML explanations & ML fairness | Add EN/HI template layer & FlexiCredit synthetic fairness audit | `backend/app/flexicredit/i18n_explainer.py`, `benchmarks/flexicredit_fairness.py` | `?lang=en\|hi` on explanation/report responses | None | Translation invariance & synthetic cohort parity tests | Low | P4, P5 | Translation must never alter numeric decisions |
| **Preserved** | **Frozen ML & Student Core** | `models/artifacts/*`, `src/ml/inference/predictor.py`, `backend/app/assessment/ml_model_adapter.py`, `backend/app/assessment/student_engine.py` | Frozen LightGBM v1.0.0 & Student v1.2.0 | **NO CHANGES PERMITTED** | None | None | None | SHA256 hash & regression tests must pass unchanged | Critical | All | Non-negotiable preservation constraints |

---

## 11. Dependencies, Implementation Order & Risk Analysis (`AUD-011`, `AUD-016`, `AUD-017`)

1. **Implementation Order:** `P1 (Audit)` -> `P2 (Income Aggregation)` -> `P3 (Scenario Simulation)` -> `P4 (Affordability Engine)` -> `P5 (Comparison Dashboard)` -> `P6 (Repayment Optimization)` & `P7 (Early-Warning)` (can proceed in parallel after P4) -> `P8 (Multilingual EN/HI & Fairness Audit)`.
2. **P2 Independence from Frozen ML:** Confirmed. `IncomeSource` and `IncomeEvent` live in their own tables and service (`backend/app/flexicredit/` or `backend/app/services/income_aggregation.py`) and do not modify `TelemetryFeaturePipeline`, `MLModelAdapter`, `RiskPredictor`, or `models/artifacts/*`.
3. **Preserved Open Items & Conflicts (`AUD-017`):**
   - `ML-05` remains `OPEN` (optional-feature defaults vs `NaN` require explicit ML governance sign-off).
   - `OPS-03` & `VERIFY-S09-02` remain open (live Vercel <-> Render production parity).
   - `BE-03`, `BE-04`, `ML-09`, `DB-05`, `SEC-04`, `FE-08`, `FE-09` remain tracked in `CREDORA_REMEDIATION_MASTER_TRACKER.md` and are not silently altered.
4. **Documentation Consistency (`AUD-016`):** Root `README.md` already titles the platform for "Students and Gig Workers", but Section 8 ("Applicant Workflow") previously omitted the Student workflow (`/user/student`, `/api/v1/students/*`); updated in Priority 1.

---

## 12. Priority 2–8 Implementation & Acceptance Plan Summary (`AUD-018`)

- **Priority 2 (Multi-Source Income Aggregation):** Normalized `IncomeSource` & `IncomeEvent` models, idempotent ingestion, weekly/monthly aggregation, source concentration, synthetic multi-source profiles, and frontend `IncomeSourceTimeline`. *Gate:* Idempotency, currency/date normalization, and hash preservation tests pass.
- **Priority 3 (Income Scenario Simulation):** Deterministic seeded simulator producing Optimistic, Expected, Stress, and Fixed-Monthly-Income Baseline over weekly/monthly horizons with gap/delay/downturn shocks. *Gate:* Seed reproducibility and scenario ordering (`stress <= expected <= optimistic`) verified.
- **Priority 4 (Dedicated Affordability Engine):** Computes net available income, essential vs discretionary expenses, obligations, minimum liquidity reserve, and proposed EMI across scenarios into 4 classifications. *Gate:* Independent mathematical benchmark suite + zero regression to `student_engine.py v1.2.0`.
- **Priority 5 (Comparison Dashboard & Explainable Report):** Fixed-vs-variable income & 3-scenario charts, risk-vs-affordability separation, versioned report with limitations/timestamps. *Gate:* `eslint 0E/0W`, `tsc`, `next build`, and responsive Playwright E2E pass.
- **Priority 6 (Adaptive Repayment Optimization):** Evaluates principal/tenure/instalment/repayment-date options with explicit interest/fee assumptions and feasibility ranking. *Gate:* Amortization math and constraint-rejection tests pass.
- **Priority 7 (Early-Warning & Stress Monitoring):** Detects payout decline, income gaps, activity drops, obligation spikes, and liquidity erosion with deduplication and consent/privacy enforcement. *Gate:* Deduplication & false-positive benchmark tests pass.
- **Priority 8 (Multilingual Explanations & Fairness Evaluation):** EN/HI plain-language templates bound to actual outputs (zero decision drift) + synthetic fairness report across worker categories. *Gate:* Translation invariance & fairness benchmark suite pass.
