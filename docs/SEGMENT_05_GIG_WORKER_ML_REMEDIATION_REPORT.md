# Segment 05 — Gig Worker ML Pipeline & Assessment Correctness Remediation Report

**Repository:** `Guneshbari/PARAKH` (CREDORA)  
**Branch:** `inti-dev` (starting HEAD: `8c3d085`)  
**Date:** 2026-12-30  
**References:**
- [CREDORA_END_TO_END_GAP_ANALYSIS.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/CREDORA_END_TO_END_GAP_ANALYSIS.md)
- [CREDORA_REMEDIATION_MASTER_TRACKER.md](file:///home/mandar/Desktop/mandar/Hackathons/PARAKH/docs/CREDORA_REMEDIATION_MASTER_TRACKER.md)

---

## 1. Executive Summary

Segment 05 remediated the critical global TreeSHAP feature-engineering omission (`ML-01`), telemetry sorting (`ML-02`), telemetry deduplication & `NaN`/`Inf`/negative filtering (`ML-03`), truthy-`or` zero-value bugs (`ML-06`), UTC date parsing & `explicit_observed_days` clamping (`ML-07`), `settings.ML_PREPROCESSOR_PATH` honoring (`ML-08`, partial), and `optional_candidates` off-by-one (`ML-09`, partial).

All 6 frozen artifacts under `models/artifacts/` retained **identical SHA-256 hashes** before and after implementation, and the separate Student deterministic engine (`credora-student-deterministic v1.2.0`) remained completely untouched and passing.

## 2. Model Artifact SHA-256 Integrity (Before == After)

| Artifact | SHA-256 Digest |
| :--- | :--- |
| `models/artifacts/credit_risk_preprocessor.joblib` | `bba8d91afebb8e88fe1e9e30567b60817c77a28afa055befe1cbf77ed4039eb2` |
| `models/artifacts/FINAL_MODEL.json` | `e8f593bd1714bd93054fa897f343b900bf5c8c39b49d4c839a061b7cd1fb626f` |
| `models/artifacts/logistic_regression_baseline.joblib` | `b92447a2f51aa246197433370152ce6ada320116d0b820e899a8049fc9136e69` |
| `models/artifacts/logistic_regression_baseline_metadata.json` | `02f593414f394459bc58ae181a8896f170e7e24bb5a7fc4fa0d180196d77c2ec` |
| `models/artifacts/volatility_aware_risk_model.joblib` | `88e8c4d6f75470a600b51e8f76fa442df7e43bb1766a7e759751a786e71c4060` |
| `models/artifacts/volatility_aware_risk_model_metadata.json` | `eee9cbb72110164a9190321017234863db3b2e4adb37455b090f940384bc9790` |

## 3. Findings Remediated

| Finding ID | Severity | Status | Root Cause & Fix |
| :--- | :---: | :--- | :--- |
| **ML-01** | CRITICAL | `VERIFICATION_PENDING` | `compute_global_shap()` called `preprocessor.transform(df)` directly on the parquet (0 `feat_eng_*` cols), imputing all 9 interaction features to constant training medians. Fixed by running `FeatureEngineer().transform(df)` first. Live SHAP run tracked under `VERIFY-S05-01`. |
| **ML-02** | HIGH | `VERIFIED_RESOLVED` | `TelemetryFeaturePipeline.extract_features()` now sorts payouts and shifts chronologically before computing time-order features. |
| **ML-03** | HIGH | `VERIFIED_RESOLVED` | Added payout/shift deduplication and skipped `None`, `NaN`, `Inf`, and negative payout amounts. |
| **ML-06** | MEDIUM | `VERIFIED_RESOLVED` | Added `_first_not_none()` helper replacing truthy `or` so legitimate `0.0` values are preserved. |
| **ML-07** | MEDIUM | `VERIFIED_RESOLVED` | `_parse_date()` converts timezone-aware datetimes to UTC before `.date()`; `explicit_observed_days` clamped to `[0, 90]`. |
| **ML-08** | MEDIUM | `PARTIALLY_REMEDIATED` | `compute_global_shap()` now honors `settings.ML_PREPROCESSOR_PATH`; `ML_MODEL_PATH`, audit action label, and bare `except` cleanup remain open. |
| **ML-09** | LOW | `PARTIALLY_REMEDIATED` | Added `loan_purpose` to `optional_candidates` (18 items matching `feature_derivation.py`); `ml_model_adapter.py:496` `utilization` clipping remains open. |
| **ML-04** | HIGH | `OPEN` | Unpinned ML deps & sklearn `1.9.1` vs `1.6.1` mismatch still open (requires dependency pinning decision). |
| **ML-05** | MEDIUM | `OPEN` | Optimistic defaults in `ml_model_adapter.py` left intact pending scoring-impact review. |

## 4. Files Modified & Added

- `backend/app/assessment/pipeline.py`
- `backend/app/services/model_version.py`
- `backend/tests/test_segment05_ml_pipeline.py` *(new — 5 tests)*
- `docs/CREDORA_END_TO_END_GAP_ANALYSIS.md` *(appended Section 26)*
- `docs/CREDORA_REMEDIATION_MASTER_TRACKER.md` *(updated `ML-01`..`09`, dashboard, `VERIFY-S05-01`, S05 log)*
- `docs/SEGMENT_05_GIG_WORKER_ML_REMEDIATION_REPORT.md` *(new)*

## 5. Test Execution Results

- **`python3 -m py_compile app/assessment/pipeline.py app/services/model_version.py`:** Exited `0`.
- **`cd backend && python3 -m pytest tests/test_segment05_ml_pipeline.py tests/test_ml_boundary.py tests/test_ml_integration.py tests/test_segment04_student_engine.py tests/test_student_workflow.py -v --tb=short`:**
  **`43 passed, 21 warnings in 5.78s`** (0 failed, 0 skipped).
- **Student engine isolation:** Verified untouched and passing (all 14 Student tests pass).

## 6. Outstanding Verification & Acceptance Verdict

- **`VERIFY-S05-01`:** Live `compute_global_shap()` execution (`tests/test_batch_d_shap_and_history.py`) pending pinned sklearn/shap + `python-multipart`.
- Prior `VERIFY-S01-*`, `VERIFY-S02-*`, and `VERIFY-S03-01` remain tracked in the master tracker.
- **Verdict:** **`IMPLEMENTATION ACCEPTED - VERIFICATION PENDING`**.
