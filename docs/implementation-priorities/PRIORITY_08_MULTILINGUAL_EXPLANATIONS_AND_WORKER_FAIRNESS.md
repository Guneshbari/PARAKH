# Priority 8 — Multilingual Explanations and Worker-Type Fairness Evaluation

**Programme:** FlexiCredit Evolution — Eight Priority Implementation Programme  
**Priority:** 8 of 8 (Final Planned Roadmap Priority)  
**Branch:** `inti-dev`  
**Starting Commit:** `e699735056bffaf2d0cfcdb53dbe399325f45f6d`  
**Current Alembic Head (Pre-P8):** `a7b8c9d0e1f2`

---

## 1. Part A — Multilingual Explanation System (`backend/app/flexicredit/explanations/`)

- **Versions:**
  - `explanation_contract`: `credora-explanation-contract-v1.0.0`
  - `english_catalog`: `credora-explanations-en-v1.0.0`
  - `hindi_catalog`: `credora-explanations-hi-v1.0.0`
  - `terminology_catalog`: `credora-financial-terminology-v1.0.0`
- **Supported Locales:** `en` (English), `hi` (Hindi). Unsupported locales fall back explicitly to `en` with `fallback_used=True` and `fallback_reason` (never silent fallback).
- **Supported Domains (7):**
  1. `STUDENT_ASSESSMENT` (`CreditAssessment` / `StudentProfile`)
  2. `GIG_WORKER_ASSESSMENT` (`CreditAssessment` / `ApplicantProfile`)
  3. `INCOME_AGGREGATION` (`IncomeSource` / `IncomeEvent` timeline)
  4. `SCENARIO_SIMULATION` (`IncomeSimulationRun`)
  5. `AFFORDABILITY` (`AffordabilityAssessment`)
  6. `REPAYMENT_OPTIMIZATION` (`RepaymentOptimizationRun`)
  7. `FINANCIAL_MONITORING` (`FinancialWarning` / `MonitoringEvaluationRun`)
- **Decision Invariance Guarantee:** Both `en` and `hi` render from the exact same persisted source record; `classification_code`, `calculation_policy_version`, `parameters` (typed numbers), and `source_entity_id` are strictly identical across locales.

---

## 2. Part B — Worker-Type Fairness Evaluation (`backend/app/flexicredit/fairness/`)

- **Versions:**
  - `fairness_evaluation`: `credora-worker-fairness-v1.0.0`
  - `cohort_definition`: `credora-worker-cohorts-v1.0.0`
  - `metric_contract`: `credora-fairness-metrics-v1.0.0`
- **Worker Categories (6):** `DELIVERY_PARTNER`, `RIDE_HAILING_DRIVER`, `FREELANCER`, `DAILY_WAGE_WORKER`, `MULTI_SOURCE_WORKER`, `UNKNOWN_OR_UNCLASSIFIED`.
- **Cohort Provenance:** Derived strictly from `ApplicantProfile.gig_work_type`, `IncomeSource` count (`>= 2` active sources -> `MULTI_SOURCE_WORKER` when explicit), or `UNKNOWN_OR_UNCLASSIFIED` — never inferred from platform names, names, or locations.
- **Statistical Rigor:**
  - Exact numerator/denominator/unit for every rate.
  - 95% Wilson score confidence intervals for binary proportions.
  - Deterministic bootstrap confidence intervals (`seed=42`, `n_boot=200`) for continuous medians/means where `n >= min_sample_size`.
  - Small-sample suppression (`min_sample_size = 5` configurable): cohorts below threshold remain visible with exact `sample_count` and `SMALL_SAMPLE` flag, with unstable rates withheld.
  - Strict separation between `REAL_PRODUCTION` and `SYNTHETIC_BENCHMARK` datasets; read-only and non-interventional; never claims `FAIR`, `UNBIASED`, or `BIAS_FREE`.

---

## 3. Persistence, Migration & APIs

- **Migration:** Linear Alembic migration `b8c9d0e1f2a3_add_fairness_evaluations_table.py` (`down_revision = "a7b8c9d0e1f2"`) persisting `WorkerFairnessEvaluation` (`worker_fairness_evaluations`).
- **Routes:**
  - `GET /api/v1/explanations/meta/locales`
  - `GET /api/v1/explanations/meta/terminology`
  - `GET /api/v1/explanations/{domain}/{source_id}?locale=en|hi`
  - `GET /api/v1/fairness/meta/policy`
  - `POST /api/v1/fairness/evaluations` (Reviewer/Admin)
  - `GET /api/v1/fairness/evaluations` (Reviewer/Admin)
  - `GET /api/v1/fairness/evaluations/{evaluation_id}` (Reviewer/Admin)
  - `GET /api/v1/fairness/evaluations/{evaluation_id}/report` (Reviewer/Admin)
  - `GET /api/v1/fairness/evaluations/{evaluation_id}/cohorts` (Reviewer/Admin)
